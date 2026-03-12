import os

import psycopg2


from dotenv import load_dotenv


class DBManager:
    """Класс работы с базой данных вакансий"""

    def __init__(self, data_base_name: str, user_name: str = 'postgres', host: str = "localhost", port: str = '5432'):
        """Метод инициализации объекта класса управления базой данных"""

        self.__name = data_base_name
        load_dotenv()
        self.__params = {'user': user_name, 'password': os.getenv("postgres_password"), 'host': host, 'port': port}
        self.__primary_keys = dict()
        self.__available_indexes = dict()


    def __current_connection(self) -> None:
        """Приватный метод создания подключения к базе данных"""

        self.__connection = psycopg2.connect(**self.__params)

    def __current_cursor(self) -> None:
        """Приватный метод создания актуального курсора для выполнения SQL-команд"""

        self.__current_connection()
        self.__cursor = self.__connection.cursor()

    def __close_connection(self) -> None:
        """Приватный метод, выполняющий сохранение изменений в базе данных и закрывающий соединение с ней"""

        self.__connection.commit()
        self.__cursor.close()
        self.__connection.close()


    def __check_data_creation(self) -> bool:
        """Приватный метод проверки существования базы данных"""

        self.__current_cursor()
        self.__cursor.execute(f"SELECT 1 FROM pg_database WHERE datname='{self.__name}'")
        is_created = False
        if self.__cursor.fetchone():
            is_created = True
        return is_created


    def create_data_base(self) -> None:
        """Метод создания новой базы данных"""

        if not self.__check_data_creation():
            self.__current_cursor()
            self.__connection.autocommit = True
            self.__cursor.execute(f'CREATE DATABASE {self.__name}')
        self.__params['dbname'] = self.__name
        self.__close_connection()


    def __detect_primary_key(self, table_name: str, described_columns: list) -> None:
        """Метод, сохраняющий название колонки, для которой устанавливается ограничение PRIMARY KEY
        при создании таблицы в базе данных"""

        for column in described_columns:
            if 'PRIMARY KEY' in column.upper():
                self.__primary_keys[table_name] = column.split(' ')[0]


    def __check_available_indexes(self, table_name: str) -> None:
        """Приватный метод получения уникальных ключей, имеющихся в указанной таблице базы данных"""

        primary_column = self.__primary_keys.get(table_name)
        if  primary_column:
            self.__current_cursor()
            self.__cursor.execute(f"SELECT {primary_column} FROM {table_name}")
            self.__available_indexes[table_name] = [index[0] for index in self.__cursor.fetchall()]

    def create_table(self, table_name: str, described_columns: list) -> None:
        """Метод создания таблиц в базе данных"""

        is_valid = False
        self.__detect_primary_key(table_name, described_columns)
        self.__current_cursor()
        self.__cursor.execute(f"SELECT EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name='{table_name}')")
        if self.__cursor.fetchone()[0]:
            is_valid = True
            self.__cursor.execute(f"SELECT column_name FROM information_schema.columns WHERE table_name='{table_name}'")
            current_columns = [column[0] for column in self.__cursor.fetchall()]
            required_columns = [column.split(' ')[0] for column in described_columns]
            for column in required_columns:
                if column not in current_columns:
                    is_valid = False
                    self.__cursor.execute(f"DROP TABLE {table_name}")
                    break
        if not is_valid:
            columns = ', '.join(described_columns)
            self.__cursor.execute(f'CREATE TABLE {table_name} ({columns})')
            self.__close_connection()
        self.__check_available_indexes(table_name)


    def write_data(self, table_name: str, data: dict) -> None:
        """Метод добавления новой строки в соответствующую таблицу базы данных"""

        primary_column = self.__primary_keys.get(table_name)
        index = data.get(primary_column)
        if primary_column and index and index not in self.__available_indexes[table_name]:
            self.__current_cursor()
            self.__cursor.execute(f"SELECT column_name FROM information_schema.columns WHERE table_name='{table_name}'")
            columns = [column[0] for column in self.__cursor.fetchall()]
            row = [data.get(key) for key in columns]
            self.__cursor.execute(f'INSERT INTO {table_name} ({', '.join(columns)}) VALUES ({', '.join(['%s'] * len(row))})', row)
            self.__close_connection()
            self.__available_indexes[table_name].append(index)
