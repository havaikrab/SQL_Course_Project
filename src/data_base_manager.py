import os

import psycopg2
from dotenv import load_dotenv


class DBManager:
    """Класс работы с базой данных"""

    def __init__(self, data_base_name: str, user_name: str = "postgres", host: str = "localhost", port: str = "5432"):
        """Метод инициализации объекта класса управления базой данных"""

        self.__name = data_base_name
        self.__user = user_name
        load_dotenv()
        self.__password = os.getenv("postgres_password", default="")
        self.__host = host
        self.__port = port
        self.__primary_keys: dict = dict()
        self.__available_indexes: dict = dict()

    def __current_connection(self) -> None:
        """Приватный метод создания подключения к базе данных"""

        self.__connection = psycopg2.connect(
            dbname=self.__name, user=self.__user, password=self.__password, host=self.__host, port=self.__port
        )

    def __current_cursor(self) -> None:
        """Приватный метод создания актуального курсора для выполнения SQL-команд"""

        self.__current_connection()
        self.__cursor = self.__connection.cursor()

    def __close_connection(self) -> None:
        """Приватный метод, выполняющий сохранение изменений в базе данных и закрывающий соединение с ней"""

        self.__connection.commit()
        self.__cursor.close()
        self.__connection.close()

    def create_data_base(self) -> None:
        """Метод создания новой базы данных"""

        connection = psycopg2.connect(user=self.__user, password=self.__password, host=self.__host, port=self.__port)
        connection.autocommit = True
        cursor = connection.cursor()
        cursor.execute(f"SELECT 1 FROM pg_database WHERE datname='{self.__name}'")
        if not cursor.fetchone():
            cursor.execute(f"CREATE DATABASE {self.__name}")
        cursor.close()
        connection.close()

    def __detect_primary_key(self, table_name: str, described_columns: list) -> None:
        """Метод, сохраняющий название колонки, для которой устанавливается ограничение PRIMARY KEY
        при создании таблицы в базе данных"""

        for column in described_columns:
            if "PRIMARY KEY" in column.upper():
                self.__primary_keys[table_name] = column.split(" ")[0]

    def __check_available_indexes(self, table_name: str) -> None:
        """Приватный метод получения уникальных ключей, имеющихся в указанной таблице базы данных"""

        primary_column = self.__primary_keys.get(table_name)
        if primary_column:
            self.__current_cursor()
            self.__cursor.execute(f"SELECT {primary_column} FROM {table_name}")
            self.__available_indexes[table_name] = [index[0] for index in self.__cursor.fetchall()]

    def create_table(self, table_name: str, described_columns: list) -> None:
        """Метод создания таблиц в базе данных"""

        is_valid = False
        self.__detect_primary_key(table_name, described_columns)
        self.__current_cursor()
        self.__cursor.execute(
            f"SELECT EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name='{table_name}')"
        )
        result = self.__cursor.fetchone()
        if result is not None and result[0]:
            is_valid = True
            self.__cursor.execute(
                f"SELECT column_name FROM information_schema.columns WHERE table_name='{table_name}'"
            )
            current_columns = [column[0] for column in self.__cursor.fetchall()]
            required_columns = [column.split(" ")[0] for column in described_columns]
            for column in required_columns:
                if column not in current_columns:
                    is_valid = False
                    self.__cursor.execute(f"DROP TABLE {table_name}")
                    break
        if not is_valid:
            columns = ", ".join(described_columns)
            self.__cursor.execute(f"CREATE TABLE {table_name} ({columns})")
            self.__close_connection()
        self.__check_available_indexes(table_name)

    def write_data(self, table_name: str, data: dict) -> None:
        """Метод добавления новой строки в соответствующую таблицу базы данных"""

        primary_column = self.__primary_keys.get(table_name)
        index = data.get(primary_column)
        if primary_column and index and index not in self.__available_indexes[table_name]:
            self.__current_cursor()
            self.__cursor.execute(
                f"SELECT column_name FROM information_schema.columns WHERE table_name='{table_name}'"
            )
            columns = [column[0] for column in self.__cursor.fetchall()]
            row = [data.get(key) for key in columns]
            self.__cursor.execute(
                f"INSERT INTO {table_name} ({', '.join(columns)}) VALUES ({', '.join(['%s'] * len(row))})", row
            )
            self.__close_connection()
            self.__available_indexes[table_name].append(index)

    def describe_hh_data(self) -> None:
        """Метод, описывающий базу данных для сохранения информации о вакансиях"""

        self.create_data_base()
        self.create_table("employers", ["employer_id varchar(10) PRIMARY KEY", "employer_name varchar(150) NOT NULL"])
        self.create_table(
            "vacancies",
            [
                "vacancy_id varchar(12) PRIMARY KEY",
                "employer_id varchar(10) NOT NULL, FOREIGN KEY (employer_id) REFERENCES employers(employer_id)",
                "vacancy_name varchar(100) NOT NULL",
                "vacancy_link varchar(100) NOT NULL",
                "salary boolean",
            ],
        )
        self.create_table(
            "salary",
            [
                "vacancy_id varchar(12) PRIMARY KEY, FOREIGN KEY (vacancy_id) REFERENCES vacancies(vacancy_id)",
                "salary_from int",
                "salary_to int",
                "salary_currency varchar(3) NOT NULL",
                "base_currency varchar(3) NOT NULL",
                "converted_from int",
                "converted_to int",
                "salary_mode varchar(10) NOT NULL",
            ],
        )

    def get_companies_and_vacancies_count(self) -> list:
        """Метод получения названия и количества вакансий каждой компании-работодателя. Возвращает список кортежей,
        в которых первой элемент - название компании, второй - количество вакансий"""

        self.__current_cursor()
        query = """SELECT employer_name, COUNT(vacancy_id)
        FROM employers JOIN vacancies USING (employer_id)
        GROUP BY employer_name
        """
        self.__cursor.execute(query)
        result = self.__cursor.fetchall()
        self.__close_connection()
        return result

    @staticmethod
    def __vacancy_description(vacancy: tuple) -> str:
        """Приватный метод, возвращающий строку с кратким описанием вакансии"""

        description = f"{vacancy[0]}, {vacancy[1]}, зарплата"
        if vacancy[2] and (vacancy[3] is not None or vacancy[4] is not None):
            if vacancy[3] is not None:
                description += f" от {vacancy[3]}"
            if vacancy[4] is not None:
                description += f" до {vacancy[4]}"
            description += f" {vacancy[5]} {vacancy[6]}."
        else:
            description += " не указана."
        description += f" Ссылка: {vacancy[7]}"
        return description

    def get_all_vacancies(self) -> list:
        """Метод, возвращающий список строк с кратким описание всех вакансий, сохраненных в базе данных"""

        result = list()
        self.__current_cursor()
        query = """
        SELECT employer_name, vacancy_name, salary, salary_from, salary_to, salary_currency, salary_mode, vacancy_link
        FROM vacancies
        FULL JOIN employers USING (employer_id)
        FULL JOIN salary USING (vacancy_id)
        """
        self.__cursor.execute(query)
        rows = self.__cursor.fetchall()
        self.__close_connection()
        for row in rows:
            result.append(DBManager.__vacancy_description(row))
        return result

    def get_avg_salary(self) -> list:
        """Метод, возвращающий список кортежей со средней зарплатой и соответствующей периодичностью выплат
        для всех имеющихся в базе данных вакансий"""

        result = list()
        self.__current_cursor()
        query = """SELECT salary_mode, AVG(converted_from), AVG(converted_to) FROM salary GROUP BY salary_mode"""
        self.__cursor.execute(query)
        rows = self.__cursor.fetchall()
        self.__close_connection()
        for row in rows:
            avg_from = row[1]
            avg_to = row[2]
            if avg_from is None:
                avg_from = 0
            if avg_to is None:
                avg_to = avg_from
            result.append((int(round((float(avg_from) + float(avg_to)) / 2, 0)), row[0]))
        return result

    def get_vacancies_with_higher_salary(self) -> list:
        """Метод, возвращающий список строк с описанием вакансий, у которых зарплата выше средней по всем вакансиям"""

        result = list()
        avg_salary = self.get_avg_salary()
        for mode in avg_salary:
            self.__current_cursor()
            query = f"""
                    SELECT employer_name, vacancy_name, salary, salary_from,
                    salary_to, salary_currency, salary_mode, vacancy_link
                    FROM vacancies
                    FULL JOIN employers USING (employer_id)
                    FULL JOIN salary USING (vacancy_id)
                    WHERE (converted_from > {mode[0]}
                    OR converted_to > {mode[0]})
                    AND salary_mode = '{mode[1]}'
                    """
            self.__cursor.execute(query)
            rows = self.__cursor.fetchall()
            self.__close_connection()
            for row in rows:
                result.append(DBManager.__vacancy_description(row))
        return result

    def get_vacancies_with_keyword(self, keywords: str) -> list:
        """Метод поиска вакансий в базе данных по ключевому слову в названии вакансии"""

        result = list()
        words_list = keywords.split(" ")
        for word in words_list:
            self.__current_cursor()
            query = f"""
            SELECT employer_name, vacancy_name, salary, salary_from,
            salary_to, salary_currency, salary_mode, vacancy_link
            FROM vacancies
            FULL JOIN employers USING (employer_id)
            FULL JOIN salary USING (vacancy_id)
            WHERE vacancy_name ILIKE '%{word}%'
            """
            self.__cursor.execute(query)
            rows = self.__cursor.fetchall()
            self.__close_connection()
            for row in rows:
                result.append(DBManager.__vacancy_description(row))
        return result
