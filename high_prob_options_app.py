import streamlit as st
import yfinance as yf
import numpy as np
import pandas as pd
from scipy.stats import norm
from twilio.rest import Client
import os

# --- Twilio Credentials from environment variables ---
TWILIO_ACCOUNT_SID = os.environ.get('TWILIO_ACCOUNT_SID')
TWILIO_AUTH_TOKEN = os.environ.get('TWILIO_AUTH_TOKEN')
TWILIO_PHONE_NUMBER = os.environ.get('TWILIO_PHONE_NUMBER')

def send_sms_alert(to_number, message):
    client = Client(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)
    message = client.messages.create(
        body=message,
        from_=TWILIO_PHONE_NUMBER,
        to=to_number
    )
    return message.sid

def calculate_prob_otm_call(stock_price, strike, days, iv):
    d2 = (np.log(stock_price / strike) + (-0.5 * iv ** 2) * (days / 365)) / (iv * np.sqrt(days / 365))
    return norm.cdf(d2)

def calculate_prob_otm_put(stock_price, strike, days, iv):
    d2 = (np.log(stock_price / strike) + (-0.5 * iv ** 2) * (days / 365)) / (iv * np.sqrt(days / 365))
    return 1 - norm.cdf(d2)

st.title("High-Probability Options Scanner (Calls & Puts) with SMS Alerts")

tickers = st.text_area("Enter tickers (comma separated):", "AAPL,MSFT,GOOGL,TSLA").split(",")
min_prob = st.slider("Minimum Probability of Profit (%)", 70, 99, 80)
days_out = st.slider("Days to Expiration", 7, 45, 14)

results = []

for ticker in [t.strip().upper() for t in tickers]:
    try:
        stock = yf.Ticker(ticker)
        price = stock.history(period="1d")["Close"].iloc[-1]
        opt_dates = stock.options
        if not opt_dates:
            continue
        expiry = opt_dates[0]
        opt_chain = stock.option_chain(expiry)
        calls = opt_chain.calls
        puts = opt_chain.puts
        iv_call = calls["impliedVolatility"].mean()
        iv_put = puts["impliedVolatility"].mean()
        # Calls
        for idx, row in calls.iterrows():
            strike = row["strike"]
            prob_otm = calculate_prob_otm_call(price, strike, days_out, iv_call)
            if prob_otm * 100 >= min_prob:
                results.append({
                    "Ticker": ticker,
                    "Type": "Call",
                    "Strike": strike,
                    "Last Price": price,
                    "Expiration": expiry,
                    "Prob_OTM (%)": round(prob_otm * 100, 2),
                    "Option Price": row["lastPrice"]
                })
        # Puts
        for idx, row in puts.iterrows():
            strike = row["strike"]
            prob_otm = calculate_prob_otm_put(price, strike, days_out, iv_put)
            if prob_otm * 100 >= min_prob:
                results.append({
                    "Ticker": ticker,
                    "Type": "Put",
                    "Strike": strike,
                    "Last Price": price,
                    "Expiration": expiry,
                    "Prob_OTM (%)": round(prob_otm * 100, 2),
                    "Option Price": row["lastPrice"]
                })
    except Exception as e:
        st.write(f"Error with {ticker}: {e}")

if results:
    df = pd.DataFrame(results)
    st.dataframe(df)
else:
    st.write("No high-probability trades found.")

# --- SMS Alert Section ---
st.header("SMS Alerts")
user_phone = st.text_input("Enter your phone number for SMS alerts (e.g., +15555555555):")
send_sms = st.button("Send SMS Alert for High-Probability Trades")

# Prepare alert message
alert_message = ""
if results:
    for trade in results:
        alert_message += (
            f"{trade['Ticker']} {trade['Type']} {trade['Strike']} "
            f"Exp:{trade['Expiration']} Prob_OTM:{trade['Prob_OTM (%)']}%\n"
        )

if send_sms and user_phone and alert_message:
    try:
        sid = send_sms_alert(user_phone, alert_message[:1600])  # SMS limit
        st.success(f"SMS sent! SID: {sid}")
    except Exception as e:
        st.error(f"Failed to send SMS: {e}")
elif send_sms and not user_phone:
    st.warning("Please enter a valid phone number.")
elif send_sms and not alert_message:
    st.warning("No high-probability trades to send.")

st.caption("This is a prototype for educational purposes only. Do not use for live trading.")