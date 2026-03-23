from psycopg2 import OperationalError

from src.data_base_manager import DBManager
from src.head_hunter_research import HHResearch


REQUIRED_EMPLOYERS = {
    "1740": "Яндекс",
    "104628": "Газпром",
    "1373": "Аэрофлот",
    "766468": "S7 Group",
    "23427": "Российские железные дороги",
    "3529": "СБЕР",
    "193400": "АВТОВАЗ",
    "577743": "Госкорпорация Росатом",
    "3776": "МТС",
    "2624085": "Вкусно — и точка",
}


def main() -> None:
    """Функция взаимодействия с пользователем"""

    vacancy_manager = DBManager("head_hunter_vacancies")
    try:
        vacancy_manager.describe_hh_data()
    except UnicodeDecodeError:
        print("""Ошибка подключения к базе данных PostgreSQL. Установите базу данных на свой ПК,
укажите правильный пароль для подключения в файле .env и снова запустите программу""")
    except OperationalError:
        print("""Ошибка подключения к базе данных PostgreSQL. Установите базу данных на свой ПК,
укажите правильный пароль для подключения в файле .env и снова запустите программу""")
    else:
        employers_info = vacancy_manager.get_companies_and_vacancies_count()
        if len(employers_info) > 0:
            print("""Добро пожаловать!
На данный момент в локальной базе данных имеется информация о следующих работодателях""")
            for employer in employers_info:
                print(f"{employer[0]} - {employer[1]} вакансий.")
        else:
            print("Добро пожаловать! На данный момент в базе данных нет информации о работодателях")
        print("""
Чтобы пополнить локальную базу данных вакансиями с сайта HH.ru введите \"ДА\" или нажмите \"Enter\"""")
        is_update = input(": ")
        if is_update.upper() in ("ДА", ""):
            keywords = input("Введите ключевые слова для поиска: ")
            print("Подождите, запрос может занять некоторое время")
            new_vacancies = HHResearch(vacancy_manager, list(REQUIRED_EMPLOYERS.keys()), text=keywords)
            new_vacancies.get_response()
            print("Список вакансий обновлен")
        print("""Введите комбинацию цифр в соответствии с предложенными ниже вариантами действий:
1 - показать список работодателей с количеством предлагаемых ими вакансий
2 - показать все имеющиеся вакансии
3 - показать среднюю зарплату по вакансиям
4 - показать вакансии, у которых зарплата выше средней по всем вакансиям
5 - показать вакансии содержащие в названии определенное слово""")
        user_choice = input(": ")
        if "1" in user_choice:
            employers_count = vacancy_manager.get_companies_and_vacancies_count()
            for employer in employers_count:
                print(f"{employer[0]} - {employer[1]} вакансий.")
        if "2" in user_choice:
            all_vacancies = vacancy_manager.get_all_vacancies()
            for vacancy in all_vacancies:
                print(vacancy)
        if "3" in user_choice:
            avg_salary = vacancy_manager.get_avg_salary()
            print("Средняя зарплата в рублях:")
            for i in avg_salary:
                print(f"{i[0]} {i[1].lower()}")
        if "4" in user_choice:
            top_salary_vacancies = vacancy_manager.get_vacancies_with_higher_salary()
            for vacancy in top_salary_vacancies:
                print(vacancy)
        if "5" in user_choice:
            vacancy_keyword = input("Введите одно или несколько ключевых слов для поиска вакансий: ")
            keyword_vacancies = vacancy_manager.get_vacancies_with_keyword(vacancy_keyword)
            for vacancy in keyword_vacancies:
                print(vacancy)


if __name__ == "__main__":
    main()
