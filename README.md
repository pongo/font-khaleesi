# Khaleesi

Кириллический OpenType-шрифт по правилам `khaleesi.py`. Строка «Дерись за меня дракон!» выглядит как «Диись за миня даконь!». В поле ввода и при копировании сохраняется исходная строка.

<img width="865" height="245" alt="font-khaleesi" src="https://github.com/user-attachments/assets/a430e09d-2820-44ee-9cea-5f1f80df8250" />

Откройте `index.html` в браузере или запустите `python -m http.server 8000` и откройте <http://localhost:8000>. Демо использует `Khaleesi.woff2` и CSS. Переключатель включает и выключает контекстные замены `calt`.

## Сборка и проверка

```sh
python -m venv .venv
# Activate the virtual environment before installing dependencies.
python -m pip install -r requirements.txt
python build_font.py
python -m unittest test_font
```

`build_font.py` берёт основные правила из `Khaleesi.get_replaces()` и добавляет детерминированную правку `ийи → ии`. Случайные замены и реакция на повторы слов остаются в боте. OpenType работает в пределах одного участка текста, который браузер передаёт шрифту. Смена шрифта, разрыв строки посреди слова и смешение кириллицы с латиницей могут менять результат. В словах с необычным смешением регистра правила на границах могут отличаться от бота.

В основе Khaleesi лежит [Noto Sans Mono](https://github.com/google/fonts/tree/097bc1b8c04c3224087c2ae95f7a923859b778cf/ofl/notosansmono). Оригинал и производный шрифт распространяются под [SIL Open Font License 1.1](vendor/OFL.txt).
