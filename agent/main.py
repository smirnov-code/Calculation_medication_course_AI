"""Точка входа: выбор Excel-файла, обработка строк и сохранение результата."""

from agent_log import get_logger, setup
from excel_processor import process_excel, save_result, select_file

logger = get_logger("agent.main")


def main() -> None:
    """Последовательно выбирает файл, размечает его и сохраняет результат."""
    # Логирование настраиваем первым: дальше все сообщения идут в консоль и в файл сессии
    log_file = setup("agent")
    logger.info("Старт агента. Лог сессии: %s", log_file)

    file_path = select_file()
    logger.info("Выбран файл: %s", file_path.name)

    df = process_excel(file_path)
    logger.info("Обработано строк: %d", len(df))

    target = save_result(df, file_path)
    logger.info("Результат сохранён: %s", target)
    logger.info("Работа завершена. Лог сессии: %s", log_file)


if __name__ == "__main__":
    main()

