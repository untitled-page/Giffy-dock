# Giffy-dock
Хочется создать заставку для Flydigi Dock 2 pro, но подогнать картинку нереально?
Решение - костыль уже тут.
Загружаем картинку, перемещаем мышью и зумим колёсиком.
Заливаем лишние диоды цветом по необходимости. Работает так же с гиф.
Есть режим отображения диодов. Можно даже нарисовать что-то при желании.

Может потом придумаю ещё функционал.
### Установка

#### Linux 
```plaintext
git clone https://github.com/untitled-page/Giffy-dock.git && cd Giffy-dock/
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 gip gip_rel5.py
```
Если вы столкнулись с ошибкой tk/tkinter, возможно он у вас не установлен.

Установить его можно следующей командой `sudo apt-get install python3-tk`

### Windows
```plaintext
soon
```