import shutil

import yaml
import os
import time
import sys
import groups_run_ukr

try:
    from colorama import init, Fore, Back, Style

    init(autoreset=True)
    HAS_COLORAMA = True
except ImportError:
    HAS_COLORAMA = False


    # Fallback colors (won't work on Windows without colorama, but won't break)
    class Fore:
        CYAN = GREEN = YELLOW = RED = BLUE = MAGENTA = WHITE = RESET = ""


    class Style:
        BRIGHT = DIM = RESET_ALL = ""


class BotInterface:

    def __init__(self, config_path="config.yaml"):
        self.config_path = config_path
        self.config = self.load_config()
        self._clear_screen()

    def _clear_screen(self):
        """Clear console screen"""
        os.system('cls' if os.name == 'nt' else 'clear')

    def _print_header(self):
        """Print elegant header"""
        header = f"""
{Fore.CYAN}{Style.BRIGHT}╔══════════════════════════════════════════════════════════════╗
║                                                              ║
║          {Fore.MAGENTA}╔═══╗  ╔═══╗  ╔═══╗  ╔═══╗  ╔═══╗  ╔═══╗            {Fore.CYAN}║
║          {Fore.MAGENTA}║ ╔═╝  ║ ╔═╝  ║ ╔═╝  ║ ╔═╝  ║ ╔═╝  ║ ╔═╝            {Fore.CYAN}║
║          {Fore.MAGENTA}║ ╚═╗  ║ ╚═╗  ║ ╚═╗  ║ ╚═╗  ║ ╚═╗  ║ ╚═╗            {Fore.CYAN}║
║          {Fore.MAGENTA}╚═══╝  ╚═══╝  ╚═══╝  ╚═══╝  ╚═══╝  ╚═══╝            {Fore.CYAN}║
║                                                              ║
║              {Fore.YELLOW}{Style.BRIGHT}БОТ КОМЕНТАРІВ FACEBOOK - ЦЕНТР КЕРУВАННЯ{Fore.CYAN}           ║
║                                                              ║
╚══════════════════════════════════════════════════════════════╝{Style.RESET_ALL}
"""
        print(header)

    def _print_box(self, title, content_lines, color=Fore.CYAN):
        """Print content in a styled box"""
        width = 60
        print(f"\n{color}{Style.BRIGHT}╔{'═' * (width - 2)}╗{Style.RESET_ALL}")
        if title:
            title_pad = (width - len(title) - 4) // 2
            print(
                f"{color}{Style.BRIGHT}║{' ' * title_pad}{Fore.YELLOW}{title}{' ' * (width - len(title) - title_pad - 4)}{color}  ║{Style.RESET_ALL}")
            print(f"{color}{Style.BRIGHT}╠{'═' * (width - 2)}╣{Style.RESET_ALL}")

        for line in content_lines:
            if line.strip():
                print(f"{color}║{Style.RESET_ALL} {line:<{width - 4}} {color}                      ║{Style.RESET_ALL}")
            else:
                print(f"{color}║{' ' * (width - 2)}║{Style.RESET_ALL}")

        print(f"{color}{Style.BRIGHT}╚{'═' * (width - 2)}╝{Style.RESET_ALL}\n")

    def _print_success(self, message):
        """Print success message"""
        print(f"{Fore.GREEN}{Style.BRIGHT}✓ {message}{Style.RESET_ALL}")

    def _print_error(self, message):
        """Print error message"""
        print(f"{Fore.RED}{Style.BRIGHT}✗ {message}{Style.RESET_ALL}")

    def _print_info(self, message):
        """Print info message"""
        print(f"{Fore.CYAN}{Style.BRIGHT}ℹ {message}{Style.RESET_ALL}")

    def _print_warning(self, message):
        """Print warning message"""
        print(f"{Fore.YELLOW}{Style.BRIGHT}⚠ {message}{Style.RESET_ALL}")

    def _loading_animation(self, message, duration=1.0):
        """Show loading animation"""
        chars = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"
        end_time = time.time() + duration
        i = 0
        while time.time() < end_time:
            sys.stdout.write(f"\r{Fore.CYAN}{chars[i % len(chars)]} {message}{Style.RESET_ALL}")
            sys.stdout.flush()
            time.sleep(0.1)
            i += 1
        sys.stdout.write("\r" + " " * (len(message) + 3) + "\r")
        sys.stdout.flush()

    def _progress_bar(self, current, total, prefix="Прогрес", length=40):
        """Display progress bar"""
        percent = ("{0:.1f}").format(100 * (current / float(total)))
        filled = int(length * current // total)
        bar = '█' * filled + '░' * (length - filled)
        print(f"\r{Fore.CYAN}{prefix}:{Style.RESET_ALL} |{Fore.GREEN}{bar}{Style.RESET_ALL}| {percent}%", end='\r')
        if current == total:
            print()

    def load_config(self):
        if not os.path.exists(self.config_path):
            # Initialize empty structure
            with open(self.config_path, "w") as f:
                yaml.safe_dump({}, f)
            return {}
        with open(self.config_path, "r") as f:
            return yaml.safe_load(f)

    def save_config(self):
        with open(self.config_path, "w") as f:
            yaml.safe_dump(self.config, f, sort_keys=False)

    # -----------------------------------------
    #  OPTION 1 — RUN THE BOT
    # -----------------------------------------
    def option_run_bot(self):
        self._clear_screen()
        self._print_header()

        self._print_box("ВИКОНАННЯ БОТА", [
            f"{Fore.YELLOW}Ініціалізація процесів бота...{Style.RESET_ALL}",
            ""
        ])

        self._loading_animation("Підготовка середовища виконання", 1.5)

        accounts_to_run = [k for k, acc in self.config.items() if acc.get("logged_in", False)]

        if not accounts_to_run:
            self._print_warning("Не знайдено вхідних облікових записів. Будь ласка, спочатку налаштуйте облікові записи.")
            input(f"\n{Fore.CYAN}Натисніть Enter, щоб продовжити...{Style.RESET_ALL}")
            return

        self._print_info(f"Знайдено {len(accounts_to_run)} активних облікових записів")
        print()

        total_groups = sum(len(self.config[acc].get("group_id", [])) for acc in accounts_to_run)
        current_group = 0

        for idx, key in enumerate(accounts_to_run, 1):
            acc = self.config[key]
            account_name = acc.get("account_name", key)

            print(
                f"\n{Fore.MAGENTA}{Style.BRIGHT}┌─ Обліковий запис {idx}/{len(accounts_to_run)}: {account_name}{Style.RESET_ALL}")
            print(f"{Fore.MAGENTA}│{Style.RESET_ALL}")

            group_ids = acc.get("group_id", [])
            for group_idx, groupid in enumerate(group_ids, 1):
                current_group += 1
                self._progress_bar(current_group, total_groups,
                                   f"Обробка групи {group_idx}/{len(group_ids)}", 30)

                print(
                    f"{Fore.MAGENTA}│{Style.RESET_ALL} {Fore.CYAN}→{Style.RESET_ALL} ID групи: {Fore.YELLOW}{groupid}{Style.RESET_ALL}")

                self._loading_animation(f"Запуск бота для групи {groupid}", 0.5)

                auto = groups_run_ukr.run(key, groupid, True)
                if not auto:
                    self._print_error(f"Бот не вдався для групи {groupid}. Обліковий запис вийшов.")
                    acc["logged_in"] = False
                    self.save_config()
                else:
                    self._print_success(f"Група {groupid} успішно завершена")

                time.sleep(0.5)

            print(f"{Fore.MAGENTA}└─ Обліковий запис {account_name} завершено{Style.RESET_ALL}\n")
            if idx < len(accounts_to_run):
                time.sleep(1)

        self._print_box("ВИКОНАННЯ ЗАВЕРШЕНО", [
            f"{Fore.GREEN}{Style.BRIGHT}Всі процеси бота успішно завершено!{Style.RESET_ALL}",
            ""
        ])

        input(f"\n{Fore.CYAN}Натисніть Enter, щоб повернутися до головного меню...{Style.RESET_ALL}")

    # -----------------------------------------
    #  OPTION 2 — FILL CONFIG
    # -----------------------------------------
    def option_fill_config(self):
        self._clear_screen()
        self._print_header()

        self._print_box("НАЛАШТУВАННЯ ОБЛІКОВОГО ЗАПИСУ", [
            f"{Fore.YELLOW}Налаштуйте параметри облікового запису{Style.RESET_ALL}",
            ""
        ])

        accounts_to_fill = [k for k, acc in self.config.items() if not acc.get("logged_in", False)]

        if not accounts_to_fill:
            self._print_warning("Всі облікові записи вже налаштовані та увійшли в систему.")
            input(f"\n{Fore.CYAN}Натисніть Enter, щоб продовжити...{Style.RESET_ALL}")
            return

        for idx, key in enumerate(accounts_to_fill, 1):
            acc = self.config[key]

            print(
                f"\n{Fore.MAGENTA}{Style.BRIGHT}┌─ Налаштування облікового запису {idx}/{len(accounts_to_fill)}: {key}{Style.RESET_ALL}")
            print(f"{Fore.MAGENTA}│{Style.RESET_ALL}")

            print(f"{Fore.MAGENTA}│{Style.RESET_ALL} {Fore.CYAN}Введіть дані облікового запису:{Style.RESET_ALL}")
            account_name = input(
                f"{Fore.MAGENTA}│{Style.RESET_ALL} {Fore.YELLOW}Ім'я облікового запису{Fore.WHITE}: {Style.RESET_ALL}").strip()

            group_ids_input = input(
                f"{Fore.MAGENTA}│{Style.RESET_ALL} {Fore.YELLOW}ID груп{Fore.WHITE} (через кому): {Style.RESET_ALL}")
            group_ids = group_ids_input.split(",")
            cleaned_groups = [int(x.strip()) for x in group_ids if x.strip().isdigit()]

            acc["account_name"] = account_name
            acc["group_id"] = cleaned_groups

            print(f"{Fore.MAGENTA}│{Style.RESET_ALL} {Fore.CYAN}Спроба входу...{Style.RESET_ALL}")
            self._loading_animation("Автентифікація облікового запису", 1.0)

            login, driver = groups_run_ukr.login(key)
            acc["logged_in"] = login

            if login:
                self._print_success(f"Вхід успішний для {account_name}")
            else:
                self._print_error(f"Вхід не вдався для {account_name}")

            self.save_config()
            print(f"{Fore.MAGENTA}└─ Налаштування збережено{Style.RESET_ALL}\n")

            if idx < len(accounts_to_fill):
                time.sleep(0.5)

        self._print_box("НАЛАШТУВАННЯ ЗАВЕРШЕНО", [
            f"{Fore.GREEN}{Style.BRIGHT}Всі налаштування успішно збережено!{Style.RESET_ALL}",
            ""
        ])

        input(f"\n{Fore.CYAN}Натисніть Enter, щоб повернутися до головного меню...{Style.RESET_ALL}")

    # -----------------------------------------
    #  OPTION 3 — DELETE CONFIG
    # -----------------------------------------
    def option_delete_config(self):
        self._clear_screen()
        self._print_header()

        self._print_box("ВИДАЛИТИ НАЛАШТУВАННЯ ОБЛІКОВОГО ЗАПИСУ", [
            f"{Fore.YELLOW}Виберіть обліковий запис для видалення{Style.RESET_ALL}",
            ""
        ])

        keys = list(self.config.keys())

        if not keys:
            self._print_warning("Облікові записи не налаштовані.")
            input(f"\n{Fore.CYAN}Натисніть Enter, щоб продовжити...{Style.RESET_ALL}")
            return

        print(f"\n{Fore.CYAN}{Style.BRIGHT}Доступні облікові записи:{Style.RESET_ALL}\n")

        for i, key in enumerate(keys, 1):
            acc = self.config[key]
            account_name = acc.get("account_name", "Без імені")
            status = f"{Fore.GREEN}● Увійшов{Style.RESET_ALL}" if acc.get("logged_in",
                                                                            False) else f"{Fore.RED}○ Вийшов{Style.RESET_ALL}"
            print(f"  {Fore.YELLOW}{i}.{Style.RESET_ALL} {Fore.CYAN}{key}{Style.RESET_ALL} → {account_name} {status}")

        print()

        try:
            choice = input(
                f"{Fore.CYAN}Виберіть обліковий запис для видалення {Fore.YELLOW}(1-{len(keys)}){Fore.CYAN}: {Style.RESET_ALL}")
            choice_num = int(choice)

            if choice_num < 1 or choice_num > len(keys):
                self._print_error("Невірний вибір.")
                input(f"\n{Fore.CYAN}Натисніть Enter, щоб продовжити...{Style.RESET_ALL}")
                return

            real_key = keys[choice_num - 1]
            acc = self.config[real_key]
            account_name = acc.get("account_name", real_key)

            print(f"\n{Fore.RED}{Style.BRIGHT}⚠ ПОПЕРЕДЖЕННЯ: Це видалить всі налаштування для:{Style.RESET_ALL}")
            print(f"  {Fore.YELLOW}Ключ облікового запису:{Style.RESET_ALL} {real_key}")
            print(f"  {Fore.YELLOW}Ім'я облікового запису:{Style.RESET_ALL} {account_name}")
            print()

            confirm = input(f"{Fore.RED}Ви впевнені? {Fore.YELLOW}(y/N){Fore.RED}: {Style.RESET_ALL}").lower()

            if confirm == "y":
                self.config[real_key]["account_name"] = ""
                self.config[real_key]["group_id"] = []
                self.config[real_key]["logged_in"] = False
                folder_path = f"Facebookprofile/{real_key}"
                if os.path.exists(folder_path):
                    shutil.rmtree(folder_path)
                self.save_config()

                self._print_box("ВИДАЛЕННЯ ЗАВЕРШЕНО", [
                    f"{Fore.GREEN}{Style.BRIGHT}Налаштування облікового запису успішно видалено!{Style.RESET_ALL}",
                    ""
                ])
            else:
                self._print_info("Видалення скасовано.")

            input(f"\n{Fore.CYAN}Натисніть Enter, щоб повернутися до головного меню...{Style.RESET_ALL}")

        except ValueError:
            self._print_error("Невірний ввід. Будь ласка, введіть число.")
            input(f"\n{Fore.CYAN}Натисніть Enter, щоб продовжити...{Style.RESET_ALL}")

    # -----------------------------------------
    #  OPTION 4 — LOGIN BACK INTO LOGGED OUT PROFILE
    # -----------------------------------------
    def login_back_into_logged_out_profile(self):
        self._clear_screen()
        self._print_header()

        self._print_box("ПОВТОРНИЙ ВХІД В ОБЛІКОВІ ЗАПИСИ", [
            f"{Fore.YELLOW}Увійти знову в облікові записи, які вийшли{Style.RESET_ALL}",
            ""
        ])

        accounts_to_relogin = [k for k, acc in self.config.items() if not acc.get("logged_in", False)]

        if not accounts_to_relogin:
            self._print_warning("Всі облікові записи вже увійшли в систему.")
            input(f"\n{Fore.CYAN}Натисніть Enter, щоб продовжити...{Style.RESET_ALL}")
            return

        self._print_info(f"Знайдено {len(accounts_to_relogin)} облікових записів, які вийшли")
        print()

        for idx, key in enumerate(accounts_to_relogin, 1):
            acc = self.config[key]
            account_name = acc.get("account_name", key)

            print(
                f"\n{Fore.MAGENTA}{Style.BRIGHT}┌─ Повторний вхід в обліковий запис {idx}/{len(accounts_to_relogin)}: {key}{Style.RESET_ALL}")
            print(f"{Fore.MAGENTA}│{Style.RESET_ALL}")
            print(f"{Fore.MAGENTA}│{Style.RESET_ALL} {Fore.CYAN}Ім'я облікового запису:{Style.RESET_ALL} {Fore.YELLOW}{account_name}{Style.RESET_ALL}")
            print(f"{Fore.MAGENTA}│{Style.RESET_ALL} {Fore.CYAN}Спроба входу...{Style.RESET_ALL}")
            self._loading_animation("Автентифікація облікового запису", 1.0)

            login, driver = groups_run_ukr.login(key)
            acc["logged_in"] = login

            if login:
                self._print_success(f"Вхід успішний для {account_name}")
            else:
                self._print_error(f"Вхід не вдався для {account_name}")

            self.save_config()
            print(f"{Fore.MAGENTA}└─ Спроба входу завершена{Style.RESET_ALL}\n")

            if idx < len(accounts_to_relogin):
                time.sleep(0.5)

        self._print_box("ПОВТОРНИЙ ВХІД ЗАВЕРШЕНО", [
            f"{Fore.GREEN}{Style.BRIGHT}Всі спроби входу оброблено!{Style.RESET_ALL}",
            ""
        ])

        input(f"\n{Fore.CYAN}Натисніть Enter, щоб повернутися до головного меню...{Style.RESET_ALL}")

    # -----------------------------------------
    # Number of profile logged in
    # -----------------------------------------
    def logged_in(self):
        num_log = []
        for key, acc in self.config.items():
            if acc.get("logged_in", False):
                num_log.append(acc["logged_in"])
        return len(num_log)

    # -----------------------------------------
    # MAIN MENU
    # -----------------------------------------
    def run(self):
        while True:
            self._clear_screen()
            self._print_header()

            logged_count = self.logged_in()
            total_slots = 50
            status_color = Fore.GREEN if logged_count > 0 else Fore.YELLOW

            menu_items = [
                f"{Fore.GREEN}{Style.BRIGHT}1.{Style.RESET_ALL} {Fore.CYAN}Запустити бота{Style.RESET_ALL}",
                f"{Fore.GREEN}{Style.BRIGHT}2.{Style.RESET_ALL} {Fore.CYAN}Заповнити файл конфігурації{Style.RESET_ALL}",
                f"{Fore.GREEN}{Style.BRIGHT}3.{Style.RESET_ALL} {Fore.CYAN}Видалити запис конфігурації{Style.RESET_ALL}",
                f"{Fore.YELLOW}{Style.BRIGHT}4.{Style.RESET_ALL} {Fore.CYAN}Увійти знову в профіль, який вийшов{Style.RESET_ALL}",
                f"{Fore.RED}{Style.BRIGHT}5.{Style.RESET_ALL} {Fore.CYAN}Вихід{Style.RESET_ALL}"
            ]

            self._print_box("ГОЛОВНЕ МЕНЮ", [
                f"{Fore.YELLOW}Активні профілі:{Style.RESET_ALL} {status_color}{Style.BRIGHT}{logged_count}/{total_slots}{Style.RESET_ALL}",
                "",
                *menu_items
            ])

            choice = input(
                f"{Fore.CYAN}{Style.BRIGHT}Виберіть опцію{Fore.YELLOW} (1-5){Fore.CYAN}: {Style.RESET_ALL}").strip()

            if choice == "1":
                self.option_run_bot()
            elif choice == "2":
                self.option_fill_config()
            elif choice == "3":
                self.option_delete_config()
            elif choice == "4":
                self.login_back_into_logged_out_profile()
            elif choice == "5":
                self._clear_screen()
                self._print_header()
                self._print_box("ДО ПОБАЧЕННЯ", [
                    f"{Fore.GREEN}{Style.BRIGHT}Дякуємо за використання бота коментарів Facebook!{Style.RESET_ALL}",
                    f"{Fore.CYAN}До побачення!{Style.RESET_ALL}",
                    ""
                ])
                time.sleep(1.5)
                break
            else:
                self._print_error("Невірний вибір. Будь ласка, виберіть 1-5.")
                time.sleep(1)


if __name__ == "__main__":
    app = BotInterface()
    app.run()

