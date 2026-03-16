from typing import Optional

import requests
from requests.exceptions import ConnectionError

from src.currency_rate_revision import ApilayerRates
from src.data_base_manager import DBManager


class HHResearch:
    """Класс получения сведений о вакансиях с сайта HH.ru"""

    def __init__(self, data_manager: DBManager, required_employers: list, text: Optional[str] = None):
        """Метод инициализации параметров запроса списка вакансий с сайта HH.ru"""

        self.__url = "https://api.hh.ru/vacancies"
        self.__headers = {"User-Agent": "HH-User-Agent"}
        self.__params: dict = {"page": 0, "per_page": 100, "text": text}
        self.__manager = data_manager
        self.__required_employers = required_employers

    @staticmethod
    def __format_data(vacancy_dict: dict) -> dict:
        """Приватный метод форматирования словаря, содержащего информацию о вакансиях"""

        result = dict()
        result["vacancy_id"] = vacancy_dict.get("id")
        result["vacancy_name"] = vacancy_dict.get("name")
        result["vacancy_link"] = vacancy_dict.get("alternate_url")
        result["employer_id"] = vacancy_dict.get("employer", dict()).get("id")
        result["employer_name"] = vacancy_dict.get("employer", dict()).get("name")
        salary = vacancy_dict.get("salary_range")
        result["salary"] = False
        if isinstance(salary, dict):
            currency = salary.get("currency")
            mode_dict = salary.get("mode")
            if isinstance(currency, str) and isinstance(mode_dict, dict):
                mode_str = mode_dict.get("name")
                if isinstance(mode_str, str):
                    result["salary_mode"] = mode_str.replace("\xa0", " ")
                else:
                    raise TypeError("Некорректный тип данных для режима выплаты зарплаты")
                result["salary"] = True
                base_currency = "RUB"
                result["base_currency"] = base_currency
                if currency == "RUR":
                    currency = base_currency
                result["salary_currency"] = currency
                currency_rates = ApilayerRates(base_currency)
                salary_from = salary.get("from")
                if isinstance(salary_from, (int, float)):
                    result["salary_from"] = round(salary_from, 0)
                salary_to = salary.get("to")
                if isinstance(salary_to, (int, float)):
                    result["salary_to"] = round(salary_to, 0)
                if currency == base_currency:
                    result["converted_from"] = result.get("salary_from")
                    result["converted_to"] = result.get("salary_to")
                else:
                    if isinstance(salary_from, (int, float)):
                        result["converted_from"] = currency_rates.convert_amount(salary_from, currency)
                    if isinstance(salary_to, (int, float)):
                        result["converted_to"] = currency_rates.convert_amount(salary_to, currency)
            else:
                raise TypeError("Некорректный тип данных для валюты или режима выплаты зарплаты")
        return result

    def __check_connect(self) -> bool:
        """Метод проверки доступа к api сайта hh.ru"""

        try:
            response = requests.head(self.__url, headers=self.__headers)
            if response.status_code == 200:
                return True
        except ConnectionError:
            return False
        return False

    def get_response(self) -> None:
        """Метод получения вакансий с сайта HH.ru. Возвращает список объектов класса Vacancy"""

        while self.__params["page"] < 20:
            if self.__check_connect():
                response = requests.get(self.__url, headers=self.__headers, params=self.__params)
                content = response.json().get("items")
                for item in content:
                    if item.get("employer", dict()).get("id") in self.__required_employers:
                        try:
                            item = HHResearch.__format_data(item)
                            self.__manager.write_data("employers", item)
                            self.__manager.write_data("vacancies", item)
                            if item["salary"]:
                                self.__manager.write_data("salary", item)
                        except TypeError:
                            continue
            self.__params["page"] += 1
        self.__params["page"] = 0
