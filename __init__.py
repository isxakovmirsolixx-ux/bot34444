from aiogram import Dispatcher

from bot.handlers import admin, balance, deals, menu, nav, requisites, support


def setup_routers(dp: Dispatcher) -> None:
    dp.include_router(nav.router)
    dp.include_router(admin.router)
    dp.include_router(requisites.router)
    dp.include_router(deals.router)
    dp.include_router(balance.router)
    dp.include_router(support.router)
    dp.include_router(menu.router)
