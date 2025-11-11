from fastapi import FastAPI
from pydantic import BaseModel
import MetaTrader5 as mt5
import pandas as pd
from datetime import datetime, timedelta
import uvicorn
app = FastAPI()

class EquityCurveResponse(BaseModel):
    equity_curve: dict

@app.get("/equity_curve/", response_model=EquityCurveResponse)
def get_equity_curve():
    # 1. Initialize Connection
    if not mt5.initialize():
        return {"error": "initialize() failed, error code =" + str(mt5.last_error())}

    # 2. Define Period (e.g., last 30 days)
    end_time = datetime.now() + timedelta(days=2)
    start_time = datetime(2025, 1, 1)

    # 3. Get all Deals (Closed Transactions)
    deals = mt5.history_deals_get(start_time, end_time)
    if not deals:
        mt5.shutdown()
        return {"error": "No deals found or error getting deals: " + str(mt5.last_error())}

    # Convert to a DataFrame for easier manipulation
    deals_df = pd.DataFrame([d._asdict() for d in deals])
    
    # Normalize time column
    if 'time' in deals_df.columns:
        deals_df['time'] = pd.to_datetime(deals_df['time'], unit='s')
    elif 'time_msc' in deals_df.columns:
        deals_df['time'] = pd.to_datetime(deals_df['time_msc'], unit='ms')
    else:
        mt5.shutdown()
        return {"error": "No 'time' or 'time_msc' in deals data"}

    deals_df.set_index('time', inplace=True)

    # 5. Build equity curve using all trade deals (exclude balance ops) with net = profit + commission
    trades_df = deals_df[deals_df['symbol'] != ''].copy()
    trades_df = trades_df.sort_index()
    trades_df['Net_Profit'] = trades_df['profit'].fillna(0) 
    
    # 6. Get the starting balance
    initial_balance = 100.00

    # 7. Calculate Cumulative Profit
    trades_df['Cumulative_PnL'] = trades_df['Net_Profit'].cumsum()

    # 8. Calculate the Equity Curve
    trades_df['Equity_Curve'] = initial_balance + trades_df['Cumulative_PnL']
    
    # 9. Convert to percentage (relative to starting balance)
    trades_df['Equity_Curve_Pct'] = (trades_df['Equity_Curve'] / initial_balance) * 100

    mt5.shutdown()
    
    return {"equity_curve": trades_df['Equity_Curve_Pct'].to_dict()}


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8001)