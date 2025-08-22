from datetime import datetime, timezone, timedelta
import json
import requests

def send_telegram_bot(api, type_api, prefix, skip_night=False):
    if skip_night:
        gmt7 = timezone(timedelta(hours=7))
        now = datetime.now(gmt7)
        current_minutes = now.hour * 60 + now.minute

        # Tổng số phút của 18:00 và 08:00
        start_minutes = 18 * 60
        end_minutes = 7 * 60
        if (current_minutes >= start_minutes or current_minutes < end_minutes):
            return
    #print(f'send_telegram_bot {api} {type_api} {prefix}')
    url = "https://api.telegram.org/bot6647049294:AAHz3swxeFbQ-c1U9I100Nov9yuD8NY6z_8/sendMessage"
    json_data = json.dumps({
            "chat_id": "677842519",
            "text": f"{prefix} {type_api}: {api}"
        })
    headers = {"Content-Type": "application/json"}
    try:
        # Đặt tiêu đề Content-Type để thông báo rằng bạn đang gửi dữ liệu JSON
        #print("send telegr json_data:" , json_data)
        response = requests.post(url, data=json_data, headers=headers)
        
        #print("send telegr response:" , response)
        # Check if the request was successful (status code 200)
        if response.status_code == 200:
            # Parse and work with the response data
            data = response.json()  # Assuming the response is in JSON format
            #print("health response:" , data)
        else:
            print(f"Request failed with status code: {response.status_code}")
    except Exception as e:
            print("Cannot connect api telegram ", url)
