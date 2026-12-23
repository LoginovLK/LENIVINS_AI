# LENIVINS_AI — тестовое задание

Выполнение тестового задания для **LENIVINS.AI** на позицию **AI Intern Product Manager / AI Intern Product Builder (Vibe Coding)**.

## Задачи

1. **Задача №1 — интерактивный лендинг-отчёт** для условной EdTech-компании NovaSkill: помогает коммерческому директору решить, переходить ли от аутсорсингового отдела продаж к собственной команде, и рассчитать нужный штат.
2. **Задача №2 — Telegram-бот** `@iloyou###`: принимает email и добавляет запись на лист «Задача 2» в Google Таблице, которая работает как база данных.

Полный текст задания — [`kb/assignment/test-assignment.md`](kb/assignment/test-assignment.md). Поля формы сдачи — [`kb/assignment/form-fields.md`](kb/assignment/form-fields.md).

## Структура

```
LENIVINS_AI/
├── AGENTS.md                     # Правила работы агента (унаследованы от KIMI_BASE)
├── README.md                     # Этот файл
├── kb/                           # Проектная документация (коммитится)
│   ├── index.md                  # Индекс документации
│   ├── assignment/               # Текст задания и поля формы
│   └── ops/                      # Правила рабочего цикла и доступа
├── landing/                      # Задача №1: статический лендинг-отчёт
├── bot/                          # Задача №2: Telegram-бот + Google Sheets
├── scripts/                      # Вспомогательные скрипты
└── memory/                       # Память агента (в .gitignore, не коммитится)
```

## Статус

- Инфраструктура проекта создана: правила, база знаний, проектная документация, приватный репозиторий.
- Следующая итерация — реализация лендинга и Telegram-бота.

## Работа с проектом

Перед началом ознакомься с `AGENTS.md`, `kb/index.md`, `kb/ops/workflow-rules.md`, затем `memory/knowledge-base.md` и `memory/module-map.md`.

Удалённый репозиторий: `https://github.com/LoginovLK/LENIVINS_AI` (private).
