# Promela labs

Лабораторные работы по курсу «Механизмы надежности и безопасности вычислительных систем», осень 2026.

## Лабораторная работа 1

Тема: **темпоральные выражения**. Формулы LTL проверяются в SPIN на моделях Promela.

Начало работы из корня репозитория:

```bash
python3 lab1/run.py --check
python3 lab1/run.py
```

Все 20 формул, пояснения и формат тестов: [lab1/README.md](lab1/README.md). Итоговый отчёт: [PDF](lab1/report/Lab1_Report.pdf), [Word](lab1/report/Lab1_Report.docx). Результаты полного запуска: **423 PASS, 0 FAIL, 0 ERROR**; [текстовый журнал](lab1/report/test_results.txt).

## Лабораторная работа 2

Вариант 7: **два манипулятора и общая станция, алгоритм Петерсона**. Начальная модель, цикл работы и 12 свойств по трём блокам: [lab2/README.md](lab2/README.md).

Симуляция из корня репозитория:

```bash
spin -p -l -u100 lab2/model.pml
```

## Инструменты

- Python 3.10 или новее; сторонние Python-библиотеки не нужны.
- SPIN с поддержкой оператора `X`.
- Компилятор C: Clang, GCC или системная команда `cc`.

На macOS SPIN устанавливается командой `brew install spin`. Компилятор входит в Xcode Command Line Tools.

Если установке SPIN мешает проверка других установленных пакетов Homebrew, использовать для одного запуска:

```bash
HOMEBREW_NO_AUTO_UPDATE=1 \
HOMEBREW_NO_INSTALLED_DEPENDENTS_CHECK=1 \
HOMEBREW_NO_INSTALL_CLEANUP=1 \
brew install homebrew/core/spin
```

Эта команда не добавляет доверия сторонним источникам пакетов.
