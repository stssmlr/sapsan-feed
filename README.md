# sapsan-feed

XML-файл із товарами DeerHunter для Pricecreator (Rozetka).
Щогодини `update.py` бере ціни й наявність із відкритих сторінок sapsan.net.ua і публікує `deerhunter.xml` у гілці `feed`.
Назви, фото й описи лежать у `template.xml`. Якщо сайт не відповідає або зникло забагато товарів, файл не змінюється.

## Prom

Папка `prom/`: кожні дві години `prom/update.py` будує окремий файл для Prom.ua і публікує `prom.xml` у гілці `prom`.
Фото для нього у форматі JPG лежать у гілці `prom-img`, бо Prom не приймає WebP. На файл для Rozetka це не впливає.
