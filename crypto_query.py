import requests
import json
import config
import datetime
#f"https://cryptodataapi.com/api/v1/market-data/klines?symbol=XRPUSDT&interval=15m&limit=1"


def get_crypto_klines_market_data(symbol="XRPUSDT",interval="15m",limit=1):
    symbol = symbol.replace("/","")
    
    crypto_market_data_url = f"https://cryptodataapi.com/api/v1/market-data/klines?symbol={symbol}T&interval={interval}&limit={limit}"
    headers = {"X-API-KEY":f"{config.crypto_data_api_key}"}

    req = requests.get(crypto_market_data_url,headers=headers)
    if req.status_code == 429: # switch to backup key
        headers = {"X-API-KEY":f"{config.crypto_data_api_key_2}"}
        req = requests.get(crypto_market_data_url,headers=headers)
        if req.status_code == 429: # switch to backup backup key
            headers = {"X-API-KEY":f"{config.crypto_data_api_key_3}"}
            req = requests.get(crypto_market_data_url,headers=headers)
    req_json = json.loads(req.text)
    #OHLCV
    # Open High Low Close Volume
    #symbol = req_json['klines'][0]['symbol']
    open_time = req_json['klines'][0]['open_time']
    #close_time = req_json['klines'][0]['close_time']
    timestamp = datetime.datetime.fromtimestamp(open_time / 1000, tz=datetime.timezone.utc) # it returns in milliseconds which needs to be adjusted to seconds
    o = req_json['klines'][0]['open']
    h = req_json['klines'][0]['high']
    l = req_json['klines'][0]['low']
    c = req_json['klines'][0]['close']
    v = req_json['klines'][0]['volume']
    trade_count = req_json['klines'][0]['trades']
    vwap = 0
    # may have to do vwap eventually, we won't yet cause we don't calculate
    #print(symbol,o,h,l,c,v)
    return timestamp,o,h,l,c,v, trade_count, vwap
    
#get_crypto_klines_market_data()