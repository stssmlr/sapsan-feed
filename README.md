# sapsan-feed

XML-файл із товарами DeerHunter для Pricecreator (Rozetka).
Щогодини `update.py` бере ціни й наявність із відкритих сторінок sapsan.net.ua і публікує `deerhunter.xml` у гілці `feed`.
Назви, фото й описи лежать у `template.xml`. Якщо сайт не відповідає або зникло забагато товарів, файл не змінюється.
