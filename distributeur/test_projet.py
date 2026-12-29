from time import sleep
from aliot.aliot_obj import AliotObj

distributeur = AliotObj("distributeur")

def start():
    distributeur.update_doc({"/doc/led_verte": True})
    sleep(5)
    distributeur.stop()

distributeur.on_start(callback=start)
distributeur.run()