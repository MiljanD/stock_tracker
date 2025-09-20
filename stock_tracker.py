
import requests
from datetime import date, timedelta
from twilio.rest import Client
import os
from dotenv import find_dotenv, load_dotenv
import smtplib
from email.message import EmailMessage


dotenv_path = find_dotenv()

load_dotenv(dotenv_path)

STOCK_DATA_API_KEY = os.getenv("STOCK_DATA_API_KEY")
STOCK_DATA_ENDPOINT = os.getenv("STOCK_DATA_ENDPOINT")

NEWS_API_KEY = os.getenv("NEWS_API_KEY")
NEWS_API_ENDPOINT = os.getenv("NEWS_API_ENDPOINT")

TWILIO_API_KEY = os.getenv("TWILIO_API_KEY")
TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN")

SENDER_PHONE_NUMBER = os.getenv("SENDER_PHONE_NUMBER")
RECEIVER_PHONE_NUMBER = os.getenv("RECEIVER_PHONE_NUMBER")

SENDER_EMAIL = os.getenv("SENDER_EMAIL")
RECEIVER_EMAIL = os.getenv("RECEIVER_EMAIL")
APP_PASSWORD = os.getenv("APP_PASSWORD")
EMAIL_PROVIDER_HOST = os.getenv("EMAIL_PROVIDER_HOST")
PORT = int(os.getenv("PORT"))



class StockTracker:
    companies = {
        "Apple Inc.": "AAPL",
        "Microsoft Corporation": "MSFT",
        "Amazon.com Inc.": "AMZN",
        "Alphabet Inc. (Google)": "GOOGL",
        "Meta Platforms Inc.": "META",
        "Tesla Inc.": "TSLA",
        "NVIDIA Corporation": "NVDA",
        "JPMorgan Chase & Co.": "JPM",
        "Berkshire Hathaway Inc.": ["BRK.A", "BRK.B"],
        "Coca-Cola Company": "KO",
        "Johnson & Johnson": "JNJ",
        "Exxon Mobil Corporation": "XOM",
        "Intel Corporation": "INTC",
        "Netflix Inc.": "NFLX",
        "PayPal Holdings Inc.": "PYPL"
    }

    def __init__(self, company_name, range_of_days):
        self.company_name = company_name
        self.range_of_days = range_of_days


    def stock_data_collection(self):
        parameters = {
            "function": "TIME_SERIES_DAILY",
            "symbol": StockTracker.companies[self.company_name],
            "apikey": STOCK_DATA_API_KEY
        }

        response = requests.get(STOCK_DATA_ENDPOINT, params=parameters)
        response.raise_for_status()
        data = response.json()

        if "Time Series (Daily)" not in data:
            raise ValueError("Unexpected response format")

        return response.json()['Time Series (Daily)']


    def generate_range_of_dates(self):
        days = int(self.range_of_days)
        if days <= 0:
            raise ValueError("Provided number of days needs to be greater than 0")

        elif int(self.range_of_days) == 1:
            selected_date = date.today() - timedelta(days=days)
            if selected_date.weekday() == 5:
                selected_date = date.today() - timedelta(days=int(days + 1))
                return selected_date.strftime("%Y-%m-%d")
            elif selected_date.weekday() == 6:
                selected_date = date.today() - timedelta(days=int(days + 2))
                return selected_date.strftime("%Y-%m-%d")
            else:
                return selected_date.strftime("%Y-%m-%d")

        else:
            range_of_dates = []
            day_count = 1
            while len(range_of_dates) < self.range_of_days:

                selected_date = date.today() - timedelta(days=day_count)
                day_of_the_week = selected_date.weekday()
                weekend = [5, 6]
                if day_of_the_week not in weekend:

                    range_of_dates.append(selected_date.strftime("%Y-%m-%d"))
                day_count += 1


            return range_of_dates


    def check_stock_price_changes(self):
        dates = self.generate_range_of_dates()
        raw_stock_data = self.stock_data_collection()
        closing_prices_in_range_of_days = [round(float(raw_stock_data[extraction_date]['4. close']), 2) for extraction_date in dates]
        percentage_of_price_change = round((float(raw_stock_data[dates[0]]['4. close']) / float(raw_stock_data[dates[-1]]['4. close']) - 1)*100, 2)

        return {"closing_prices": closing_prices_in_range_of_days, "percentage_of_change": percentage_of_price_change}


    def collect_latest_news(self):
        dates = self.generate_range_of_dates()
        parameters = {
            "q": StockTracker.companies[self.company_name],
            "from":dates[0],
            "sortBy": "publishedAt",
            "apiKey": NEWS_API_KEY
        }

        response = requests.get(NEWS_API_ENDPOINT, params=parameters)
        response.raise_for_status()

        return response.json()["articles"]


    def news_extraction(self):
        raw_news_data = self.collect_latest_news()

        filtered_news = [{"author": news["source"]["name"], "title": news["title"], "desc": news["description"]}
                         for news in raw_news_data[:2]]

        return filtered_news


    def generate_message(self):
        stock_price_changes = self.check_stock_price_changes()
        latest_news = self.news_extraction()
        percentage_of_change = stock_price_changes["percentage_of_change"]
        current_value = stock_price_changes["closing_prices"][0]
        message = ""
        if percentage_of_change > 0:
            message = (f"The price of {self.company_name} stock has increased by {percentage_of_change}%.\n"
                       f"Current value is: {current_value}$.")
        elif percentage_of_change < 0:
            message = (f"The price of {self.company_name} stock has decreased by {percentage_of_change}%.\n"
                       f"Current value is: {current_value}$.")
        else:
            message = (f"The price of {self.company_name} stock is on same value as before.\n"
                       f"Current value is: {current_value}$.")

        message = f"{message}\nRelated news:"

        related_news_message = ""
        for news in latest_news:
            related_news_message += (f"\n*** News by {news["author"]} ***\n"
                                     f"     News Title: {news["title"]}\n"
                                     f"     Description:{news["desc"]}\n"
                                     )

        return message + related_news_message


    def send_notification_by_whatsapp(self):
        account_sid = TWILIO_API_KEY
        auth_token = TWILIO_AUTH_TOKEN
        client = Client(account_sid, auth_token)
        message = self.generate_message()

        message = client.messages.create(
            from_=f"whatsapp:{SENDER_PHONE_NUMBER}",
            body=message,
            to=f"whatsapp:{RECEIVER_PHONE_NUMBER}"
        )

        print(message.status)


    def send_notification_by_email(self):
        message = self.generate_message()
        email = EmailMessage()
        email["Subject"] = f"Subject:Track of {self.company_name} stock price"
        email["From"] = SENDER_EMAIL
        email["To"] = RECEIVER_EMAIL
        email.set_content(message)

        with smtplib.SMTP(EMAIL_PROVIDER_HOST, PORT) as connection:
            connection.starttls()
            connection.login(user=SENDER_EMAIL, password=APP_PASSWORD)
            connection.send_message(email)



if __name__ == "__main__":
    stock_tracker = StockTracker("Meta Platforms Inc.", 5)

    stock_tracker.send_notification_by_whatsapp()
    stock_tracker.send_notification_by_email()

