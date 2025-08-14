import asyncio
import logging

import aiohttp
from aiohttp import ClientError
from config import app_config
from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt
from rich.table import Table

from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
    before_sleep_log
)

from cache import account_cache, items_cache
from logging_config import setup_logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


COMMON_RETRY = retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=10),
    retry=retry_if_exception_type((ClientError, asyncio.TimeoutError)),
    before_sleep=before_sleep_log(logger, logging.WARNING),
    reraise=True
)

console = Console()


class InteractiveClient:
    def __init__(self):
        self.session = None
        self.current_account = None
        self.server_url = app_config.SERVER_URL
        self.logger = setup_logging()
        self.commands = {
            "help": self.show_help,
            "login": self.login,
            "logout": self.logout,
            "items": self.show_items,
            "buy": self.buy_item,
            "sell": self.sell_item,
            "credits": self.show_balance,
            "exit": self.exit
        }

    async def start(self):
        self.session = aiohttp.ClientSession()
        console.print("[bold green]Добро пожаловать в игровой клиент![/]")
        console.print("Введите 'help' для списка команд")

        while True:
            try:
                user_input = Prompt.ask("\nВведите команду").strip().split()
                if not user_input:
                    continue

                cmd = user_input[0].lower()
                args = user_input[1:]

                if cmd in self.commands:
                    await self.commands[cmd](*args)
                else:
                    console.print("[red]Неизвестная команда[/]")

            except (KeyboardInterrupt, EOFError):
                await self.exit()
                break
            except Exception as e:
                console.print(f"[red]Ошибка: {e}[/]")

    async def show_help(self):
        """Показать список команд"""
        help_text = """
                    [bold]Доступные команды:[/]
                      login <ник> - Войти в аккаунт
                      items - Показать все предметы
                      items <bought|tobuy> - Показать купленные|некупленные предметы
                      buy <предмет> - Купить предмет
                      sell <предмет> - Продать предмет
                      credits - Показать баланс
                      exit - Выйти из клиента
                      help - Эта справка
                    """
        console.print(help_text)

    @COMMON_RETRY
    async def login(self, nickname=None):
        if self.current_account is not None:
            console.print("[red]Вы уже авторизованы!\nДля начала выйдите из аккаунта с помощью logout[/]")
            return
        if not nickname:
            nickname = Prompt.ask("Введите ваш никнейм")

        if nickname in account_cache:
            self.current_account = account_cache[nickname]
            console.print(f"[green]Успешный вход! Баланс: {self.current_account['credits']} credits[/]")
            self.logger.warning(f"Данные аккаунта {nickname} из кэша")
            return
        try:
            async with self.session.post(f"{self.server_url}/login/{nickname}") as resp:
                if resp.status == 200:
                    data = await resp.json()
                    self.current_account = data
                    account_cache[nickname] = data
                    console.print(f"[green]Успешный вход! Баланс: {self.current_account['credits']} credits[/]")
                else:
                    console.print("[red]Ошибка входа![/]")
        except Exception as e:
            self.logger.error(f"Ошибка авторизации: {str(e)}")
            if nickname in account_cache:
                self.current_account = account_cache[nickname]
                return
            console.print("[red]Ошибка входа![/]")

    @COMMON_RETRY
    async def get_items(self):
        """Получение предметов с кэшированием"""
        cache_key = "all_items"

        if cache_key in items_cache:
            self.logger.warning("Получение предметов из кэша")
            return items_cache[cache_key]

        try:
            async with self.session.get(f"{self.server_url}/items") as resp:
                if resp.status == 200:
                    items = await resp.json()
                    # Сохранение в кэш
                    items_cache[cache_key] = items
                    self.logger.warning("Предметы сохранены в кэш")
                    return items
                raise Exception(f"HTTP error: {resp.status}")
        except Exception as e:
            self.logger.error(f"Ошибка получения предметов: {str(e)}")
            if cache_key in items_cache:
                return items_cache[cache_key]
            raise

    @COMMON_RETRY
    async def show_items(self, filter=None):
        """Показать все доступные предметы"""
        try:
                items = await self.get_items()

                if not items:
                    console.print("[yellow]Нет доступных предметов[/]")
                    return

                # Создаем красивую таблицу
                table = Table(title="Доступные предметы", box=box.ROUNDED)
                table.add_column("ID", style="cyan", width=4)
                table.add_column("Название", style="magenta")
                table.add_column("Цена", style="green")
                table.add_column("В инвентаре", style="yellow")

                for idx, item in enumerate(items, 1):
                    in_inventory = "✓" if self.current_account\
                                          and item["name"] in self.current_account.get("items", []) else "✗"
                    if not filter or (filter and ((filter == "bought" and in_inventory == "✓")
                                                  or (filter == "tobuy" and in_inventory == "✗"))):
                        table.add_row(
                            str(idx),
                            item["name"],
                            str(item["price"]),
                            in_inventory
                        )

                console.print(table)

                # Подсказка для покупки
                if self.current_account and filter is None or (filter and filter != "bought"):
                    console.print("\nДля покупки введите: buy [название предмета]")
        except Exception as e:
            console.print("[red]Не удалось загрузить список предметов[/]")
            console.print(f"[red]Ошибка: {str(e)}[/]")

    @COMMON_RETRY
    async def show_balance(self):
        """Показать текущий баланс"""
        if self.current_account:
            credits = self.current_account["credits"]

            panel = Panel(
                f"[bold]Ваш баланс:[/] [bright_white]{credits}[/] [yellow]credits[/]",
                title="Баланс",
                title_align="left",
                style="green",
                border_style="green",
                width=30
            )
            console.print(panel)

            # Показываем самые дорогие доступные предметы
            async with self.session.get(f"{self.server_url}/items") as resp:
                if resp.status == 200:
                    items = await resp.json()
                    affordable = [item for item in items if item["price"] <= credits \
                                  and item["name"] not in self.current_account.get("items", [])]
                    if affordable:
                        console.print(f"\nВы можете купить: {', '.join(item['name'] for item in affordable)}")
        else:
            console.print("[red]Сначала войдите в аккаунт (команда login)[/]")

    @COMMON_RETRY
    async def buy_item(self, item_name: str = None):
        if not self.current_account:
            console.print("[red]Сначала войдите в аккаунт![/red]")
            return

        if not item_name:
            console.print("[red]Введите название товара через пробел![/red]")
            return

        async with self.session.post(
            f"{self.server_url}/buy/{self.current_account['nickname']}/{item_name}"
        ) as resp:
            if resp.status == 200:
                self.current_account = await resp.json()
                console.print(f"[green]Куплено: {item_name}[/green]")
            else:
                error = await resp.json()
                console.print(f"[red]Ошибка: {error.get('detail', 'Unknown error')}[/red]")

    @COMMON_RETRY
    async def sell_item(self, item_name: str):
        if not self.current_account:
            console.print("[red]Сначала войдите в аккаунт![/red]")
            return

        async with self.session.post(
            f"{self.server_url}/sell/{self.current_account['nickname']}/{item_name}"
        ) as resp:
            if resp.status == 200:
                self.current_account = await resp.json()
                console.print(f"[green]Продано: {item_name}[/green]")
            else:
                error = await resp.json()
                console.print(f"[red]Ошибка: {error.get('detail', 'Unknown error')}[/red]")

    async def logout(self):
        if not self.current_account:
            console.print("[yellow]Вы не авторизованы[/]")
            return

        nickname = self.current_account["nickname"]

        self.current_account = None
        console.print(f"[green]Вы вышли из аккаунта {nickname}[/]")

    @COMMON_RETRY
    async def exit(self):
        """Выйти из клиента"""
        if self.session and not self.session.closed:
            await self.session.close()
        console.print("[bold green]До свидания![/]")
        raise SystemExit


async def main():
    client = InteractiveClient()
    await client.start()

if __name__ == "__main__":
    asyncio.run(main())