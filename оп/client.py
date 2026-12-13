import hashlib
import json
import time
import uuid
import re
import math
from getpass import getpass
import matplotlib.pyplot as plt
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError


class oshibka_api(Exception):
    pass


class klient_api:

    def __init__(self):
        self.adres_servera = 'http://127.0.0.1:8000'
        self.api_key = None

    def zapros(self, metod, put, dannye=None, zashchishchennyj=True):
        telo = '' if dannye is None else json.dumps(dannye, ensure_ascii=False, separators=(',', ':'))
        zagolovki = {'Accept': 'application/json'}
        if dannye is not None:
            zagolovki['Content-Type'] = 'application/json; charset=utf-8'
        if zashchishchennyj:
            if not self.api_key:
                raise oshibka_api('Сначала войдите в систему.')
            marshrut, _, parametry = put.partition('?')
            vremya = str(int(time.time() * 1000))
            nonce = str(uuid.uuid4())
            spisok_parametrov = [metod.upper(), marshrut, parametry, telo, vremya, nonce]
            tekst = json.dumps(spisok_parametrov, ensure_ascii=False, separators=(',', ':'))
            podpis = hashlib.md5((tekst + self.api_key).encode('utf-8')).hexdigest()
            zagolovki.update({'Authorization': 'Bearer ' + podpis, 'X-Timestamp': vremya, 'X-Nonce': nonce})
        zapros = Request(self.adres_servera + put, data=None if dannye is None else telo.encode('utf-8'), headers=zagolovki, method=metod)
        try:
            with urlopen(zapros, timeout=8) as otvet:
                soderzhimoe = otvet.read()
                return json.loads(soderzhimoe) if soderzhimoe else None
        except HTTPError as oshibka:
            try:
                opisanie = json.loads(oshibka.read()).get('detail', '')
                if isinstance(opisanie, list):
                    opisanie = '; '.join((str(element.get('msg', element)) for element in opisanie))
            except (ValueError, AttributeError):
                opisanie = 'Ошибка сервера'
            raise oshibka_api(f'HTTP {oshibka.code}: {opisanie}') from None
        except (URLError, TimeoutError, OSError):
            raise oshibka_api('Не удалось подключиться к серверу. Проверьте, запущен ли sortirovka.py.') from None

    def reg(self, login_polzovatelya, parol):
        return self.zapros('POST', '/api/auth/register', {'username': login_polzovatelya, 'password': parol}, False)

    def vhod(self, login_polzovatelya, parol):
        rezultat = self.zapros('POST', '/api/auth/login', {'username': login_polzovatelya, 'password': parol}, False)
        self.api_key = rezultat['api_key']
        return rezultat

    def vyhod(self):
        self.api_key = None


class prilozhenie_sortirovki:
    def __init__(self):
        self.klient = klient_api()
        self.login_polzovatelya = ''

    def vvod_chisel(self):
        stroka = input('Введите целые числа через пробел или запятую: ')
        if not stroka.strip():
            raise ValueError('Введите целые числа через пробел или запятую.')
        return [int(chislo) for chislo in re.split(r'[,;\s]+', stroka.strip()) if chislo]

    def vvod_id(self):
        nomer = int(input('ID массива: '))
        if nomer < 1:
            raise ValueError('ID массива должен быть положительным.')
        return nomer

    def pokaz_massiv(self, massiv):
        print('ID массива:', massiv['id'])
        print('Исходный массив:', massiv['values'])
        rezultat = massiv['sorted']
        print('Отсортированный массив:', rezultat if rezultat is not None else 'Не отсортирован')

    def reg(self):
        login = input('Логин: ')
        parol = getpass('Пароль: ')
        print(self.klient.reg(login, parol)['message'])

    def vhod(self):
        login = input('Логин: ')
        parol = getpass('Пароль: ')
        print(self.klient.vhod(login, parol)['message'])
        self.login_polzovatelya = login

    def vyhod(self):
        self.klient.vyhod()
        self.login_polzovatelya = ''
        print('Вы вышли из учётной записи.')

    def sozdat_massiv(self):
        znacheniya = self.vvod_chisel()
        self.pokaz_massiv(self.klient.zapros('POST', '/api/arrays', {'values': znacheniya}))

    def gen_massiv(self):
        razmer = int(input('Размер (1–1000): '))
        minimum = int(input('Минимум: '))
        maksimum = int(input('Максимум: '))
        dannye = {'size': razmer, 'min_value': minimum, 'max_value': maksimum}
        self.pokaz_massiv(self.klient.zapros('POST', '/api/arrays/generate', dannye))

    def get_massiv(self):
        nomer = self.vvod_id()
        self.pokaz_massiv(self.klient.zapros('GET', f'/api/arrays/{nomer}'))

    def get_diapazon(self):
        nomer = self.vvod_id()
        nachalo = int(input('Начальный индекс (с 0): '))
        konec = int(input('Конечный индекс (включительно): '))
        rezultat = self.klient.zapros('GET', f'/api/arrays/{nomer}/range?start={nachalo}&end={konec}')
        print('Диапазон:', rezultat['values'])

    def izmen_massiv(self):
        nomer = self.vvod_id()
        znacheniya = self.vvod_chisel()
        print('1. В начало\n2. В конец\n3. После индекса')
        vybor = input('Положение: ')
        pozicii = {'1': 'start', '2': 'end', '3': 'after'}
        if vybor not in pozicii:
            raise ValueError('Некорректное положение.')
        dannye = {'values': znacheniya, 'position': pozicii[vybor]}
        if vybor == '3':
            dannye['index'] = int(input('Индекс (с 0): '))
        self.pokaz_massiv(self.klient.zapros('PATCH', f'/api/arrays/{nomer}', dannye))

    def del_massiv(self):
        nomer = self.vvod_id()
        if input('Удалить массив? (да/нет): ').strip().lower() == 'да':
            self.klient.zapros('DELETE', f'/api/arrays/{nomer}')
            print('Массив удалён.')

    def pokazat_vse_grafiki(self, shagi, ishodnyj_massiv):
        kolvo_shagov = len(shagi)
        stolbcov = 2 if kolvo_shagov <= 4 else 3
        strok = math.ceil(kolvo_shagov / stolbcov)

        minimum = min(0, min(min(shag) for shag in shagi), min(ishodnyj_massiv, default=0))
        maksimum = max(0, max(max(shag) for shag in shagi), max(ishodnyj_massiv, default=0))
        otstup = max((maksimum - minimum) * 0.15, 1)
        minimum -= otstup
        maksimum += otstup

        figura, osi = plt.subplots(strok, stolbcov, figsize=(stolbcov * 5, strok * 4))
        if hasattr(osi, 'flat'):
            osi_spisok = list(osi.flat)
        else:
            osi_spisok = [osi]

        for nomer_shaga, znacheniya in enumerate(shagi):
            os = osi_spisok[nomer_shaga]
            cvet = '#25856a' if nomer_shaga == kolvo_shagov - 1 else '#477dba'
            stolbcy = os.bar(range(len(znacheniya)), znacheniya, color=cvet)
            os.axhline(0, color='black', linewidth=0.8)
            os.set_ylim(minimum, maksimum)
            os.set_title(f'Состояние {nomer_shaga + 1}')
            os.set_xlabel('Индекс')
            os.set_ylabel('Значение')
            if len(znacheniya) <= 20:
                os.set_xticks(range(len(znacheniya)))
                os.bar_label(stolbcy, padding=2)
            os.grid(axis='y', alpha=0.2)

        for pustaya_os in osi_spisok[kolvo_shagov:]:
            pustaya_os.axis('off')

        figura.suptitle('Все состояния пирамидальной сортировки', fontsize=14)
        figura.tight_layout()
        plt.show()

    def sort_massiv(self):
        nomer = self.vvod_id()
        rezultat = self.klient.zapros('POST', f'/api/arrays/{nomer}/sort')
        print('Исходный массив:', rezultat['source'])
        print('Отсортированный массив:', rezultat['sorted'])
        shagi = rezultat['steps']
        print('Количество состояний:', len(shagi))
        if not shagi:
            return
        for i, shag in enumerate(shagi, start=1):
            print(f'Состояние {i}: {shag}')
        print('Откроется окно со всеми графиками сразу.')
        self.pokazat_vse_grafiki(shagi, rezultat['source'])

    def obnovit_istoriyu(self):
        rezultat = self.klient.zapros('GET', '/api/history')
        print('Количество записей:', rezultat['total'])
        nazvaniya = {'sozdanie': 'Создание', 'generaciya': 'Генерация', 'izmenenie': 'Изменение', 'udalenie': 'Удаление', 'sortirovka': 'Сортировка'}
        for zapis in reversed(rezultat['history']):
            print(f"\nID: {zapis['id']} | {zapis['vremya']} | {nazvaniya.get(zapis['dejstvie'], zapis['dejstvie'])}")
            print('Входные данные:', zapis['input'])
            print('Результат:', zapis['output'])

    def ochistit_istoriyu(self):
        if input('Очистить историю? (да/нет): ').strip().lower() == 'да':
            self.klient.zapros('DELETE', '/api/history')
            print('История очищена.')

    def smena_parol(self):
        staryj = getpass('Старый пароль: ')
        novyj = getpass('Новый пароль: ')
        rezultat = self.klient.zapros('PATCH', '/api/auth/password', {'old_password': staryj, 'new_password': novyj})
        print(rezultat['message'])
        self.vyhod()

    def zapusk(self):
        while True:
            try:
                print('\n=== Пирамидальная сортировка ===')
                if not self.klient.api_key:
                    print('1. Регистрация\n2. Вход\n0. Завершить программу')
                    vybor = input('Выберите действие: ')
                    if vybor == '0':
                        break
                    dejstviya = {'1': self.reg, '2': self.vhod}
                else:
                    print('Пользователь:', self.login_polzovatelya)
                    print('1. Создать массив\n2. Сгенерировать массив\n3. Получить массив\n4. Получить диапазон\n5. Добавить элементы\n6. Выполнить сортировку\n7. Удалить массив\n8. Просмотреть историю\n9. Очистить историю\n10. Сменить пароль\n0. Выйти из аккаунта')
                    vybor = input('Выберите действие: ')
                    dejstviya = {
                        '1': self.sozdat_massiv,
                        '2': self.gen_massiv,
                        '3': self.get_massiv,
                        '4': self.get_diapazon,
                        '5': self.izmen_massiv,
                        '6': self.sort_massiv,
                        '7': self.del_massiv,
                        '8': self.obnovit_istoriyu,
                        '9': self.ochistit_istoriyu,
                        '10': self.smena_parol,
                        '0': self.vyhod
                    }
                if vybor in dejstviya:
                    dejstviya[vybor]()
                else:
                    print('Неизвестная команда.')
            except (oshibka_api, ValueError) as oshibka:
                print('Ошибка:', oshibka)
            except (EOFError, KeyboardInterrupt):
                print('\nПрограмма завершена.')
                break
        self.klient.vyhod()


if __name__ == '__main__':
    prilozhenie_sortirovki().zapusk()
