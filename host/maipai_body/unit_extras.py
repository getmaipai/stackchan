# ruff: noqa: E501
"""Per-unit extras the settings page edits and pushes to the unit (firmware patches U02 to U05, Train 4).

Four small services share one pattern: the host keeps the owner's choice in a small JSON file (so a
unit that is off still gets it later), checks it with the same rules the firmware uses, and sends it
through the unit's own tools.

* Word reactions (U02): a table of words that show a face, play a quiet sound, draw a face extra and
  optionally dance. The unit holds the table and matches the words; the page edits it.
* Clock and time zone (U03): the host sets the unit's clock (it never asks a public time server) and
  the zone is one of a short list.
* Network test (U04): the unit's own plain-words check of Wi-Fi, the link to this host and the
  private network, with the one thing to do about the first problem.
* Unit details (U05): the firmware version, release tag, image trust, slot and free memory.

``screen_text`` folds accents out of any text that is drawn on the unit's screen, because the screen
font has no accents.
"""

from __future__ import annotations

import json
import logging
import os
import re
import tempfile
import threading
import time
import unicodedata
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from maipai_bot_host.hal.errors import BodyLost
from maipai_bot_host.i18n import normalize
from maipai_bot_host.spelling_aliases import upgrade_keys
from maipai_bot_host.tailnet_address import host_tailnet_address

from maipai_body import tailnet_seal
from maipai_body.faces import CAPTION_SIZES, FaceError, valid_color
from maipai_body.sntp_probe import HOST as TIME_HOST
from maipai_body.sntp_probe import POPULAR as TIME_POPULAR
from maipai_body.sntp_probe import SourceError, check_source
from maipai_body.sntp_probe import probe as time_probe

logger = logging.getLogger("maipai_body.unit_extras")

# ---------------------------------------------------------------------------------------------
# Messages. English and Spanish; the other page languages read English (their page words are in i18n).
# ---------------------------------------------------------------------------------------------

_MESSAGES: dict[str, dict[str, str]] = {
    "en": {
        "no_unit": "No unit is selected. Choose a unit, then try again.",
        "offline": "The unit is not connected. It is saved here and goes to the unit when it reconnects.",
        "refused": "The unit refused it: {why}. Fix that and try again.",
        "unreachable": "The unit is not connected, so it could not be asked. Check that it is on and near the router, then try again.",
        "old_firmware": "This unit's firmware does not have {what}. Update the unit's firmware, then try again.",
        "react_rows": "The reactions must be a list of at most {max} rows. Remove some rows and save again.",
        "react_row": "Row {n}: {why}. Fix that row and save again.",
        "react_phrase": "the words must be 2 to 23 letters or numbers",
        "react_face": "the face must be none, happy, sad, angry, doubtful or sleepy",
        "react_sound": "the sound must be none, success, popup, goodbye, charged, needs_you or vibration",
        "react_dance": "the dance must be none, happy, robot or look_around",
        "react_empty": "a reaction needs at least a face, a sound or a dance",
        "react_dup": "those words are already in the table",
        "react_text": "write each reaction on one line as: words | face | sound | dance",
        "zone": "The time zone {value!r} is not in the list. Pick a zone from the list.",
        "clock_set": "The clock is set from this computer.",
        "person_name": "A person needs a name of 1 to 24 letters, numbers or spaces. Type a name and save again.",
        "person_wake": "A wake phrase is 3 to 24 letters, numbers or spaces. Type a shorter or longer phrase, or leave it empty.",
        "person_many": "The list holds at most {max} people. Remove one, then add the new one.",
        "person_unknown": "That person is not in the list. Add them first.",
        "person_applied": "{name}'s face color and caption size were sent to the unit.",
        "bad_file": "The file {path} could not be read. Fix or remove it; the built-in choices are used meanwhile.",
        "travel_key": "A Tailscale auth key is 16 to 200 letters, numbers or dashes with no spaces (it starts with tskey-). Paste the whole key and try again.",
        "travel_plain_link": "This robot's link to the hub is not encrypted, so the key was not sent (a key sent in the clear could be read on your Wi-Fi). Type the key on the robot's own Wi-Fi setup page instead, or turn on the encrypted link and try again.",
        "travel_saved": "Saved on the unit. It joins Tailscale the next time it cannot reach your hub, then erases the key.",
        "travel_forgot": "The unit forgot its Tailscale key, the hub address and its place on your Tailscale network.",
        "travel_nothing": "Paste a Tailscale auth key or the hub's Tailscale address, or choose Forget the key.",
        "travel_peer": "The hub's Tailscale address looks like 100.x.x.x (four numbers with dots). Copy it from your Tailscale admin console and try again.",
        "travel_bad_key": "The unit did not accept that key. Make a new one-time key in your Tailscale admin console and paste it again.",
        "travel_not_built": "This unit's firmware was built without Tailscale. Update the firmware, then try again.",
        "travel_running": "The unit is joining Tailscale right now. Restart it first, then forget the key.",
        "tailnet_found": "Found this computer's Tailscale address: {found}. Save it to use it.",
        "tailnet_same": "Found this computer's Tailscale address: {found}. It is already saved.",
        "tailnet_none": "This computer has no Tailscale address. Install Tailscale on it and sign in, then reload this page.",
        "tailnet_differs": "Saved: {saved}. This computer now has: {found}. Use {found}?",
        "tailnet_save": "Save",
        "tailnet_use": "Use {found}",
        "away_t1": "1. Get a key",
        "away_t2": "2. Home address",
        "away_t3": "3. On the robot",
        "away_s1": "Open the Tailscale keys page, sign in and make a new key. Pick these options:",
        "away_o1": "One-time use: leave Reusable off.",
        "away_o2": "Ephemeral: turn it on.",
        "away_o3": "Tag: add tag:robot.",
        "away_get": "Get a key",
        "away_s3a": "On the robot, swipe up and tap the Wi-Fi tile, then Change Wi-Fi to open setup, or join the Wi-Fi named stackchan-XXXX on your phone and open the setup page.",
        "away_s3b": "The six-digit code is on the robot's screen.",
        "away_s3c": "Paste the key into Travel key (optional) and the address into Home hub's private address (optional), then press Save.",
        "away_pic": "What the robot's setup page looks like",
        "away_key_label": "Key from step 1",
        "away_send": "Send the key",
        "away_key_first": "Paste the key first.",
        "away_live": "Right now",
        "away_l_key": "Key on the robot",
        "away_l_joined": "Joined your network",
        "away_l_ip": "Robot's private address",
        "away_l_route": "Route to your hub",
        "away_yes": "Yes",
        "away_no": "No",
        "away_erased": "Used, then erased",
        "away_none_yet": "None yet",
        "away_route_home": "Your home network",
        "away_route_private": "Your private network",
        "away_waiting": "Waiting for the key on the robot.",
        "away_key_off1": "This robot talks to your host over a link that is not encrypted yet, so the key is not sent from here. Use step 3 on the robot instead.",
        "away_key_off2": "The encrypted link is off in the robot's default image; turning it on needs a firmware update.",
        "away_send_sealed": "Send to robot",
        "away_sealed_note": "The key is sealed with the robot's pairing key before it leaves this computer.",
        "seal_unpaired_host": "Pair this host with the robot once, then the key can be sent from here.",
        "seal_stored": "Key stored on the robot",
        "seal_joined": "Joined",
        "seal_not_yet": "Not yet",
        "seal_restart": "Key stored on the robot. The robot restarts to use it.",
        "seal_not_paired": "The robot has no pairing key yet. Pair this host with the robot once, then send the key again.",
        "seal_locked": "The robot is locked. Unlock it, then send the key again.",
        "seal_no_challenge": "The robot had no fresh code ready for the key. Send the key again.",
        "seal_expired": "That took too long and the robot's code ran out. Send the key again.",
        "seal_bad_seal": "The robot could not open the sealed key, so this host's pairing key does not match the robot's. Pair this host with the robot again, then send the key again.",
        "seal_bad_key": "That is not a Tailscale key. It starts with tskey- and is 20 to 160 characters. Make a new key in your Tailscale admin console and paste it again.",
        "seal_lockout": "Too many wrong tries. The robot will not take a key for 5 minutes. Wait, then send the key again.",
        "seal_bad_reply": "The robot's answer was not understood. Update the robot's firmware, then send the key again.",
        "pair_paired": "Paired",
        "pair_not_paired": "Not paired",
        "pair_offline": "Robot is offline",
        "pair_unit_unpaired": "The robot says it is not paired with this computer. Press Pair now to pair it.",
        "pair_host_unpaired": "The robot is paired, but this computer does not have its key. Press Pair now to pair again.",
        "pair_button": "Pair now",
        "pair_digits": "Look at the robot's screen. Type the six digits shown there, then press Approve.",
        "pair_after_approve": "Now tap Keep on the robot within 60 seconds.",
        "pair_waiting": "Waiting for you to tap Keep on the robot",
        "pair_too_long": "That took too long. Press Pair now to start again.",
        "pair_forget_button": "Forget pairing",
        "pair_forget_ask": "Forget this robot's pairing key? The robot and this computer both erase it. You can pair again with Pair now.",
        "pair_forgot": "Pairing removed. Press Pair now to pair again.",
        "pair_forget_host_failed": "The robot erased its pairing key, but this computer could not remove its own copy. Press Forget pairing again.",
        "pair_lost_key": "This robot lost its pairing key, so the old key on this computer was removed. Press Pair now.",
        "pair_has_key": "The robot already holds a pairing key. Press Forget pairing, then Pair now.",
        "pair_locked": "The robot is locked. Unlock it, then press Pair now.",
        "pair_bad_address": "The robot's server address must start with ws://. Fix it in the robot's Wi-Fi setup.",
        "pair_bad_url": "The server address must start with ws://. Type a plain ws:// address, then press Pair now.",
        "pair_running": "A pairing is already running. Finish it on the robot or wait 5 minutes.",
        "pair_no_key": "The robot could not make a key. Press Pair now again.",
        "pair_no_connection": "The robot cannot reach this computer. Check its Wi-Fi, then press Pair now.",
        "pair_old_firmware": "This robot's firmware cannot start pairing from here. Update the robot's firmware, then press Pair now again.",
        "time_bad": "That is not a server name or address. Use a name like time.example.com or an address like 192.0.2.10.",
        "time_empty": "Type a server name or address, or choose one from the list.",
        "time_too_long": "That server name is too long. Use 63 characters or fewer, or pick a shorter name.",
        "time_bad_character": "A server name can use only letters, digits, dots and dashes. Remove anything else and save again.",
        "time_not_saved": "The robot could not save its time server. Try again, and if it still fails, restart the robot.",
        "time_old_firmware": "This robot's firmware cannot change its time server yet. Update the firmware.",
        "time_offline": "The robot is not connected. Your choice is kept and goes to it when it reconnects.",
        "time_host": "This computer sets the time. Nothing outside your home is contacted.",
        "time_not_yet": "Has not synced yet",
        "time_no_reply": "No reply from the server",
        "time_network_down": "The network is down",
        "time_synced": "Last synced {ago}, {ms} ms off",
        "time_stale": "Last synced {ago}, {ms} ms off. That is old; check the server name.",
        "time_ago_second": "1 second ago",
        "time_ago_seconds": "{n} seconds ago",
        "time_ago_minute": "1 minute ago",
        "time_ago_minutes": "{n} minutes ago",
        "time_ago_hour": "1 hour ago",
        "time_ago_hours": "{n} hours ago",
        "time_ago_day": "1 day ago",
        "time_ago_days": "{n} days ago",
        "time_test_host": "This computer sets the time, so there is nothing to test. Nothing outside your home is contacted.",
        "time_test_ahead": "This computer is {ms} ms ahead of {server}.",
        "time_test_behind": "This computer is {ms} ms behind {server}.",
        "time_test_same": "This computer matches {server} to the millisecond.",
        "time_test_no_answer": "No answer from that server in 3 seconds. Check the name.",
        "time_test_not_found": "That name was not found. Check the spelling, or try an address.",
        "time_test_bad_reply": "That server answered with something that is not the time. Pick another server.",
    },
    "es": {
        "no_unit": "No hay ninguna unidad elegida. Elige una unidad y vuelve a intentarlo.",
        "offline": "La unidad no esta conectada. Se guarda aqui y llega a la unidad cuando se reconecte.",
        "refused": "La unidad lo rechazo: {why}. Corrigelo y vuelve a intentarlo.",
        "unreachable": "La unidad no esta conectada, asi que no se le pudo preguntar. Comprueba que este encendida y cerca del router, y vuelve a intentarlo.",
        "old_firmware": "El firmware de esta unidad no tiene {what}. Actualiza el firmware de la unidad y vuelve a intentarlo.",
        "react_rows": "Las reacciones deben ser una lista de {max} filas como maximo. Quita algunas filas y guarda otra vez.",
        "react_row": "Fila {n}: {why}. Corrige esa fila y guarda otra vez.",
        "react_phrase": "las palabras deben tener de 2 a 23 letras o numeros",
        "react_face": "la cara debe ser none, happy, sad, angry, doubtful o sleepy",
        "react_sound": "el sonido debe ser none, success, popup, goodbye, charged, needs_you o vibration",
        "react_dance": "el baile debe ser none, happy, robot o look_around",
        "react_empty": "una reaccion necesita al menos una cara, un sonido o un baile",
        "react_dup": "esas palabras ya estan en la tabla",
        "react_text": "escribe cada reaccion en una linea asi: palabras | cara | sonido | baile",
        "zone": "La zona horaria {value!r} no esta en la lista. Elige una zona de la lista.",
        "clock_set": "El reloj se puso con la hora de este ordenador.",
        "person_name": "Una persona necesita un nombre de 1 a 24 letras, numeros o espacios. Escribe un nombre y guarda otra vez.",
        "person_wake": "Una frase de llamada tiene de 3 a 24 letras, numeros o espacios. Escribe una frase mas corta o mas larga, o dejala vacia.",
        "person_many": "La lista tiene como maximo {max} personas. Quita una y anade la nueva.",
        "person_unknown": "Esa persona no esta en la lista. Anadela primero.",
        "person_applied": "El color de cara y el tamano de subtitulos de {name} se enviaron a la unidad.",
        "bad_file": "No se pudo leer el archivo {path}. Corrigelo o quitalo; mientras tanto se usan las opciones incluidas.",
        "travel_key": "Una clave de Tailscale tiene de 16 a 200 letras, numeros o guiones, sin espacios (empieza por tskey-). Pega la clave entera y vuelve a intentarlo.",
        "travel_plain_link": "El enlace de este robot con el hub no esta cifrado, asi que la clave no se envio (una clave enviada sin cifrar se podria leer en tu Wi-Fi). Escribe la clave en la pagina de configuracion Wi-Fi del propio robot, o activa el enlace cifrado y vuelve a intentarlo.",
        "travel_saved": "Guardada en la unidad. Se une a Tailscale la proxima vez que no llegue a tu hub y despues borra la clave.",
        "travel_forgot": "La unidad olvido su clave de Tailscale, la direccion del hub y su lugar en tu red de Tailscale.",
        "travel_nothing": "Pega una clave de Tailscale o la direccion de Tailscale del hub, o elige Olvidar la clave.",
        "travel_peer": "La direccion de Tailscale del hub es como 100.x.x.x (cuatro numeros con puntos). Copiala de tu consola de Tailscale y vuelve a intentarlo.",
        "travel_bad_key": "La unidad no acepto esa clave. Crea una clave nueva de un solo uso en tu consola de Tailscale y pegala otra vez.",
        "travel_not_built": "El firmware de esta unidad se creo sin Tailscale. Actualiza el firmware y vuelve a intentarlo.",
        "travel_running": "La unidad se esta uniendo a Tailscale ahora. Reiniciala primero y luego olvida la clave.",
        "tailnet_found": "Se encontro la direccion de Tailscale de este ordenador: {found}. Guardala para usarla.",
        "tailnet_same": "Se encontro la direccion de Tailscale de este ordenador: {found}. Ya esta guardada.",
        "tailnet_none": "Este ordenador no tiene direccion de Tailscale. Instala Tailscale en el e inicia sesion, y luego recarga esta pagina.",
        "tailnet_differs": "Guardada: {saved}. Este ordenador ahora tiene: {found}. Usar {found}?",
        "tailnet_save": "Guardar",
        "tailnet_use": "Usar {found}",
        "away_t1": "1. Consigue una clave",
        "away_t2": "2. Direccion de casa",
        "away_t3": "3. En el robot",
        "away_s1": "Abre la pagina de claves de Tailscale, inicia sesion y crea una clave nueva. Elige estas opciones:",
        "away_o1": "Un solo uso: deja Reusable apagado.",
        "away_o2": "Ephemeral: enciendelo.",
        "away_o3": "Etiqueta: anade tag:robot.",
        "away_get": "Conseguir una clave",
        "away_s3a": "En el robot, desliza hacia arriba, toca Wi-Fi y luego Cambiar Wi-Fi para abrir la configuracion, o conecta el telefono al Wi-Fi llamado stackchan-XXXX y abre la pagina de configuracion.",
        "away_s3b": "El codigo de seis digitos esta en la pantalla del robot.",
        "away_s3c": "Pega la clave en Travel key (optional) y la direccion en Home hub's private address (optional), y pulsa Save.",
        "away_pic": "Asi se ve la pagina de configuracion del robot",
        "away_key_label": "Clave del paso 1",
        "away_send": "Enviar la clave",
        "away_key_first": "Pega primero la clave.",
        "away_live": "Ahora mismo",
        "away_l_key": "Clave en el robot",
        "away_l_joined": "Unido a tu red",
        "away_l_ip": "Direccion privada del robot",
        "away_l_route": "Ruta a tu hub",
        "away_yes": "Si",
        "away_no": "No",
        "away_erased": "Usada y borrada",
        "away_none_yet": "Ninguna todavia",
        "away_route_home": "Tu red de casa",
        "away_route_private": "Tu red privada",
        "away_waiting": "Esperando la clave en el robot.",
        "away_key_off1": "Este robot habla con tu host por un enlace que aun no esta cifrado, asi que la clave no se envia desde aqui. Usa el paso 3 en el robot.",
        "away_key_off2": "El enlace cifrado esta apagado en la imagen normal del robot; encenderlo necesita una actualizacion del firmware.",
        "away_send_sealed": "Enviar al robot",
        "away_sealed_note": "La clave se sella con la clave de emparejamiento del robot antes de salir de este ordenador.",
        "seal_unpaired_host": "Empareja este host con el robot una vez y despues la clave se podra enviar desde aqui.",
        "seal_stored": "Clave guardada en el robot",
        "seal_joined": "Unido",
        "seal_not_yet": "Todavia no",
        "seal_restart": "Clave guardada en el robot. El robot se reinicia para usarla.",
        "seal_not_paired": "El robot aun no tiene clave de emparejamiento. Empareja este host con el robot una vez y envia la clave otra vez.",
        "seal_locked": "El robot esta bloqueado. Desbloquealo y envia la clave otra vez.",
        "seal_no_challenge": "El robot no tenia un codigo nuevo listo para la clave. Envia la clave otra vez.",
        "seal_expired": "Tardo demasiado y el codigo del robot caduco. Envia la clave otra vez.",
        "seal_bad_seal": "El robot no pudo abrir la clave sellada, asi que la clave de emparejamiento de este host no coincide con la del robot. Empareja este host con el robot otra vez y envia la clave otra vez.",
        "seal_bad_key": "Eso no es una clave de Tailscale. Empieza por tskey- y tiene de 20 a 160 caracteres. Crea una clave nueva en tu consola de Tailscale y pegala otra vez.",
        "seal_lockout": "Demasiados intentos fallidos. El robot no aceptara una clave durante 5 minutos. Espera y envia la clave otra vez.",
        "seal_bad_reply": "No se entendio la respuesta del robot. Actualiza el firmware del robot y envia la clave otra vez.",
        "pair_paired": "Emparejado",
        "pair_not_paired": "Sin emparejar",
        "pair_offline": "El robot esta sin conexion",
        "pair_unit_unpaired": "El robot dice que no esta emparejado con este ordenador. Pulsa Emparejar ahora para emparejarlo.",
        "pair_host_unpaired": "El robot esta emparejado, pero este ordenador no tiene su clave. Pulsa Emparejar ahora para emparejar otra vez.",
        "pair_button": "Emparejar ahora",
        "pair_digits": "Mira la pantalla del robot. Escribe los seis digitos que aparecen alli y pulsa Aprobar.",
        "pair_after_approve": "Ahora toca Conservar en el robot en menos de 60 segundos.",
        "pair_waiting": "Esperando a que toques Conservar en el robot",
        "pair_too_long": "Tardo demasiado. Pulsa Emparejar ahora para empezar otra vez.",
        "pair_forget_button": "Olvidar emparejamiento",
        "pair_forget_ask": "Olvidar la clave de emparejamiento de este robot? El robot y este ordenador la borran. Puedes emparejar otra vez con Emparejar ahora.",
        "pair_forgot": "Emparejamiento quitado. Pulsa Emparejar ahora para emparejar otra vez.",
        "pair_forget_host_failed": "El robot borro su clave, pero este ordenador no pudo quitar su copia. Pulsa Olvidar emparejamiento otra vez.",
        "pair_lost_key": "Este robot perdio su clave de emparejamiento, asi que se quito la clave vieja de este ordenador. Pulsa Emparejar ahora.",
        "pair_has_key": "El robot ya tiene una clave de emparejamiento. Pulsa Olvidar emparejamiento y luego Emparejar ahora.",
        "pair_locked": "El robot esta bloqueado. Desbloquealo y pulsa Emparejar ahora.",
        "pair_bad_address": "La direccion del servidor del robot debe empezar por ws://. Corrigela en la configuracion Wi-Fi del robot.",
        "pair_bad_url": "La direccion del servidor debe empezar por ws://. Escribe una direccion ws:// sencilla y pulsa Emparejar ahora.",
        "pair_running": "Ya hay un emparejamiento en marcha. Terminalo en el robot o espera 5 minutos.",
        "pair_no_key": "El robot no pudo crear una clave. Pulsa Emparejar ahora otra vez.",
        "pair_no_connection": "El robot no llega a este ordenador. Revisa su Wi-Fi y pulsa Emparejar ahora.",
        "pair_old_firmware": "El firmware de este robot no puede iniciar el emparejamiento desde aqui. Actualiza el firmware del robot y pulsa Emparejar ahora otra vez.",
        "time_bad": "Eso no es un nombre ni una direccion de servidor. Usa un nombre como time.example.com o una direccion como 192.0.2.10.",
        "time_empty": "Escribe el nombre o la direccion de un servidor, o elige uno de la lista.",
        "time_too_long": "Ese nombre de servidor es demasiado largo. Usa 63 caracteres o menos, o elige un nombre mas corto.",
        "time_old_firmware": "El firmware de este robot aun no puede cambiar su servidor de hora. Actualiza el firmware.",
        "time_host": "Este ordenador pone la hora. No se contacta nada fuera de tu casa.",
        "time_test_ahead": "Este ordenador va {ms} ms adelantado respecto a {server}.",
        "time_test_behind": "Este ordenador va {ms} ms atrasado respecto a {server}.",
        "time_test_no_answer": "Ese servidor no contesto en 3 segundos. Revisa el nombre.",
    },
}


class ExtrasError(ValueError):
    """A rejected setting. The message says what went wrong and what to do, in the page language. ``code`` names a refusal the page can act on (has_key)."""

    def __init__(self, message: str = "", code: str = "") -> None:
        super().__init__(message)
        self.code = code


PAIR_KEEP_S = 60  # after the host approves, the owner has this long to tap Keep on the robot
PAIR_TOTAL_S = 330  # the whole exchange, from Pair now to the result


def say(lang: str | None, key: str, **values: object) -> str:
    code = normalize(lang)
    table = _MESSAGES.get(code) or _MESSAGES["en"]
    return (table.get(key) or _MESSAGES["en"][key]).format(**values)


# ---------------------------------------------------------------------------------------------
# Screen text: the unit's font has no accents.
# ---------------------------------------------------------------------------------------------

_LATIN1 = "aaaaaaaceeeeiiiidnooooo/ouuuuytsaaaaaaaceeeeiiiidnooooo/ouuuuyty"  # U+00C0 to U+00FF, as the firmware reads them


def fold(text: str) -> str:
    """Lower-case ASCII words, as the firmware folds text before it looks for a reaction.

    Accents come off (Latin-1 letters only: anything else is a gap), the sharp s is ``ss``, the ae
    ligature is ``ae``, an apostrophe vanishes and any other mark is a single space.
    """
    out: list[str] = []
    pending = False
    for ch in text or "":
        code = ord(ch)
        piece = ""
        if code < 0x80:
            if ch.isascii() and ch.isalnum():
                piece = ch.lower()
            elif ch == "'":
                continue
        elif 0xC0 <= code <= 0xFF:
            mapped = _LATIN1[code - 0xC0]
            if code in (0xDF,):
                piece = "ss"
            elif code in (0xC6, 0xE6):
                piece = "ae"
            elif mapped != "/":
                piece = mapped
        if not piece:
            if out:
                pending = True
            continue
        if pending:
            out.append(" ")
        pending = False
        out.append(piece)
    return "".join(out)


def screen_text(text: str) -> str:
    """Text for the unit's screen: accents removed, everything else kept (case and punctuation too)."""
    cleaned: list[str] = []
    for ch in text or "":
        if ch == "ß":
            cleaned.append("ss")
        elif ch in "æÆ":
            cleaned.append("ae" if ch == "æ" else "AE")
        elif ch in "øØ":
            cleaned.append("o" if ch == "ø" else "O")
        elif ch in "ðÐ":
            cleaned.append("d" if ch == "ð" else "D")
        elif ch in "þÞ":
            cleaned.append("th")
        elif ch == "¿" or ch == "¡":
            continue
        else:
            decomposed = unicodedata.normalize("NFKD", ch)
            base = "".join(c for c in decomposed if not unicodedata.combining(c))
            cleaned.append(base if base.isascii() else "")
    return "".join(cleaned)


# ---------------------------------------------------------------------------------------------
# Shared file store and tool call helpers
# ---------------------------------------------------------------------------------------------


def _config_dir() -> Path:
    return Path.home() / ".config" / "maipai"


class _JsonFile:
    def __init__(self, path: Path) -> None:
        self.path = path
        self._lock = threading.Lock()
        self.problem: str | None = None

    def read(self) -> dict[str, Any]:
        with self._lock:
            try:
                raw = json.loads(self.path.read_text())
            except FileNotFoundError:
                return {}
            except (OSError, ValueError):
                self.problem = say("en", "bad_file", path=self.path)
                logger.warning(self.problem)
                return {}
            return raw if isinstance(raw, dict) else {}

    def write(self, data: Mapping[str, Any]) -> None:
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=self.path.parent, prefix=".extras-")
            try:
                with os.fdopen(fd, "w") as handle:
                    handle.write(json.dumps(data, indent=2, sort_keys=True) + "\n")
                os.replace(tmp, self.path)
            except OSError:
                Path(tmp).unlink(missing_ok=True)
                raise


def _reply(result: object) -> dict[str, Any]:
    if isinstance(result, Mapping):
        return dict(result)
    if isinstance(result, (str, bytes)):
        try:
            parsed = json.loads(result)
        except ValueError:
            return {}
        return parsed if isinstance(parsed, dict) else {}
    return {}


class _Tools:
    """One call to a unit's tool with the same timeout and reply reading everywhere."""

    def __init__(self, call: Callable[..., object], timeout: float = 6.0) -> None:
        self._call = call
        self._timeout = timeout

    def __call__(self, unit_id: str, name: str, arguments: dict[str, object]) -> dict[str, Any]:
        return _reply(self._call(name, arguments, device_id=unit_id, timeout=self._timeout))


# ---------------------------------------------------------------------------------------------
# U02: word reactions
# ---------------------------------------------------------------------------------------------

_TRAVEL_KEY = re.compile(r"^[A-Za-z0-9\-]{16,200}$")
_TAILNET_ADDR = re.compile(r"^100\.\d{1,3}\.\d{1,3}\.\d{1,3}$")
_TAILSCALE_KEYS_URL = "https://login.tailscale.com/admin/settings/keys"
REACT_MAX = 40
REACT_FACES = ("none", "happy", "sad", "angry", "doubtful", "sleepy")
REACT_SOUNDS = ("none", "success", "popup", "goodbye", "charged", "needs_you", "vibration")
REACT_DANCES = ("none", "happy", "robot", "look_around")
REACT_MIN_PHRASE = 2
REACT_MAX_PHRASE = 23

# The built-in table. The firmware has the same rows in maipai_react_core.h; a test keeps them equal.
DEFAULT_REACTIONS: tuple[tuple[str, str, str, str], ...] = (
    ('hello', 'happy', '', ''),
    ('thanks', 'happy', 'success', ''),
    ('thank you', 'happy', 'success', ''),
    ('love', 'happy', '', 'happy'),
    ('sorry', 'sad', '', ''),
    ('good night', 'sleepy', 'goodbye', ''),
    ('hola', 'happy', '', ''),
    ('gracias', 'happy', 'success', ''),
    ('te quiero', 'happy', '', 'happy'),
    ('lo siento', 'sad', '', ''),
    ('buenas noches', 'sleepy', 'goodbye', ''),
    ('bonjour', 'happy', '', ''),
    ('merci', 'happy', 'success', ''),
    ('je taime', 'happy', '', 'happy'),
    ('je t aime', 'happy', '', 'happy'),
    ('desole', 'sad', '', ''),
    ('bonne nuit', 'sleepy', 'goodbye', ''),
    ('hallo', 'happy', '', ''),
    ('danke', 'happy', 'success', ''),
    ('ich liebe dich', 'happy', '', 'happy'),
    ('tut mir leid', 'sad', '', ''),
    ('gute nacht', 'sleepy', 'goodbye', ''),
    ('ola', 'happy', '', ''),
    ('obrigado', 'happy', 'success', ''),
    ('obrigada', 'happy', 'success', ''),
    ('te amo', 'happy', '', 'happy'),
    ('desculpa', 'sad', '', ''),
    ('boa noite', 'sleepy', 'goodbye', ''),
    ('ciao', 'happy', '', ''),
    ('grazie', 'happy', 'success', ''),
    ('ti voglio bene', 'happy', '', 'happy'),
    ('scusa', 'sad', '', ''),
    ('buonanotte', 'sleepy', 'goodbye', ''),
)


@dataclass(frozen=True)
class Reaction:
    say: str
    face: str = "none"
    sound: str = "none"
    dance: str = "none"

    def to_wire(self) -> dict[str, str]:
        return {
            "say": self.say,
            "face": self.face,
            "sound": "" if self.sound == "none" else self.sound,
            "dance": "" if self.dance == "none" else self.dance,
        }

    def to_json(self) -> dict[str, str]:
        return {
            "say": self.say,
            "face": self.face,
            "sound": self.sound,
            "dance": self.dance,
        }


def default_reactions() -> list[Reaction]:
    return [
        Reaction(r[0], r[1] or "none", r[2] or "none", r[3] or "none")
        for r in DEFAULT_REACTIONS
    ]


def clean_reactions(rows: object, lang: str | None = None) -> list[Reaction]:
    """The table checked with the firmware's own rules. Raises ``ExtrasError`` with the first problem."""
    if not isinstance(rows, (list, tuple)) or len(rows) > REACT_MAX:
        raise ExtrasError(say(lang, "react_rows", max=REACT_MAX))
    out: list[Reaction] = []
    seen: set[str] = set()
    for index, row in enumerate(rows, start=1):
        if not isinstance(row, Mapping):
            raise ExtrasError(say(lang, "react_row", n=index, why=say(lang, "react_text")))
        phrase = fold(str(row.get("say", "")))
        face = str(row.get("face") or "none")
        sound = str(row.get("sound") or "none")
        dance = str(row.get("dance") or "none")

        def fail(key: str, n: int = index) -> ExtrasError:
            return ExtrasError(say(lang, "react_row", n=n, why=say(lang, key)))

        if not REACT_MIN_PHRASE <= len(phrase) <= REACT_MAX_PHRASE:
            raise fail("react_phrase")
        if face not in REACT_FACES:
            raise fail("react_face")
        if sound not in REACT_SOUNDS:
            raise fail("react_sound")
        if dance not in REACT_DANCES:
            raise fail("react_dance")
        if face == sound == dance == "none":
            raise fail("react_empty")
        if phrase in seen:
            raise fail("react_dup")
        seen.add(phrase)
        out.append(Reaction(phrase, face, sound, dance))
    return out


def reactions_to_text(rows: list[Reaction]) -> str:
    return "\n".join(f"{r.say} | {r.face} | {r.sound} | {r.dance}" for r in rows)


def reactions_from_text(text: str, lang: str | None = None) -> list[Reaction]:
    """One reaction per line: ``words | face | sound | dance`` (missing columns mean none)."""
    rows: list[dict[str, str]] = []
    for number, line in enumerate((text or "").splitlines(), start=1):
        if not line.strip():
            continue
        cells = [c.strip() for c in line.split("|")]
        if len(cells) > 4 or not cells[0]:
            raise ExtrasError(say(lang, "react_row", n=number, why=say(lang, "react_text")))
        cells += [""] * (4 - len(cells))
        rows.append(dict(zip(("say", "face", "sound", "dance"), cells, strict=True)))
    return clean_reactions(rows, lang)


class ReactionStore:
    """The owner's reaction table per unit (Device-Id); a unit with none saved uses the built-in table."""

    def __init__(self, path: Path | None = None) -> None:
        self._file = _JsonFile(path or _config_dir() / "stackchan-reactions.json")

    @property
    def problem(self) -> str | None:
        return self._file.problem

    def get(self, unit_id: str) -> list[Reaction] | None:
        raw = self._file.read().get(unit_id)
        if raw is None:
            return None
        try:
            return clean_reactions(raw)
        except ExtrasError:
            return None

    def set(self, unit_id: str, rows: list[Reaction]) -> None:
        data = self._file.read()
        data[unit_id] = [r.to_json() for r in rows]
        self._file.write(data)

    def reset(self, unit_id: str) -> None:
        data = self._file.read()
        if unit_id in data:
            del data[unit_id]
            self._file.write(data)


# ---------------------------------------------------------------------------------------------
# U03: clock and time zone
# ---------------------------------------------------------------------------------------------

# The firmware's list, west to east (maipai_tz_core.h); a test keeps them equal. id, label.
ZONES: tuple[tuple[str, str], ...] = (
    ("pacific_honolulu", "Honolulu"),
    ("america_anchorage", "Anchorage"),
    ("america_los_angeles", "Los Angeles"),
    ("america_denver", "Denver"),
    ("america_phoenix", "Phoenix"),
    ("america_chicago", "Chicago"),
    ("america_mexico_city", "Mexico City"),
    ("america_new_york", "New York"),
    ("america_bogota", "Bogota"),
    ("america_halifax", "Halifax"),
    ("america_sao_paulo", "Sao Paulo"),
    ("atlantic_azores", "Azores"),
    ("utc", "UTC"),
    ("europe_london", "London"),
    ("europe_lisbon", "Lisbon"),
    ("europe_paris", "Paris"),
    ("europe_berlin", "Berlin"),
    ("europe_madrid", "Madrid"),
    ("europe_rome", "Rome"),
    ("europe_athens", "Athens"),
    ("africa_cairo", "Cairo"),
    ("europe_moscow", "Moscow"),
    ("asia_dubai", "Dubai"),
    ("asia_karachi", "Karachi"),
    ("asia_kolkata", "Delhi"),
    ("asia_dhaka", "Dhaka"),
    ("asia_bangkok", "Bangkok"),
    ("asia_shanghai", "Beijing"),
    ("asia_tokyo", "Tokyo"),
    ("australia_sydney", "Sydney"),
    ("pacific_auckland", "Auckland"),
)
ZONE_IDS = tuple(z[0] for z in ZONES)

# The robot's time source tools and feature word (firmware SF135). One constant for each name; nothing else in the host spells them out.
TIME_SET_SOURCE = "self.time.set_source"
TIME_GET_SOURCE = "self.time.get_source"
TIME_STATUS = "self.time.status"
TIME_FEATURE = "time_source"


def zone_iana(zone_id: str) -> str:
    """``america_new_york`` is ``America/New_York``."""
    if zone_id == "utc":
        return "UTC"
    region, _, rest = zone_id.partition("_")
    return f"{region.capitalize()}/{'_'.join(w.capitalize() for w in rest.split('_'))}"


def _offsets(info: Any = None) -> tuple[int, int]:
    """UTC offsets in seconds on 15 January and 15 July; ``None`` means this computer's own zone rules."""

    def at(month: int) -> int:
        stamp = datetime(2026, month, 15, 12, tzinfo=UTC).astimezone(info)
        delta = stamp.utcoffset()
        return int(delta.total_seconds()) if delta else 0

    return at(1), at(7)


def guess_zone(local: Any = None) -> str | None:
    """The listed zone whose winter and summer offsets match this computer's, or None."""
    want = _offsets(local)  # no argument: this computer's own rules, summer time included
    for zone_id in ZONE_IDS:
        try:
            if _offsets(ZoneInfo(zone_iana(zone_id))) == want:
                return zone_id
        except ZoneInfoNotFoundError:
            continue
    return None


class ClockStore:
    """Per robot: the time zone and the time source, in one file. An entry is ``{"zone": id, "source": name}``; the older form (the zone id alone) still reads."""

    def __init__(self, path: Path | None = None) -> None:
        self._file = _JsonFile(path or _config_dir() / "stackchan-clock.json")

    def _entry(self, unit_id: str) -> dict[str, Any]:
        value = self._file.read().get(unit_id)
        if isinstance(value, str):
            return {"zone": value}
        return dict(value) if isinstance(value, dict) else {}

    def _put(self, unit_id: str, **fields: str) -> None:
        data = self._file.read()
        data[unit_id] = {**self._entry(unit_id), **fields}
        self._file.write(data)

    def get(self, unit_id: str) -> str | None:
        value = self._entry(unit_id).get("zone")
        return value if value in ZONE_IDS else None

    def set(self, unit_id: str, zone: str) -> None:
        self._put(unit_id, zone=zone)

    def get_source(self, unit_id: str) -> str | None:
        """The time source the person chose for this robot (``host`` or a server name), or None when none was chosen."""
        value = self._entry(unit_id).get("source")
        try:
            return check_source(value) if value else None
        except SourceError:
            return None

    def set_source(self, unit_id: str, source: str) -> None:
        self._put(unit_id, source=source)


# ---------------------------------------------------------------------------------------------
# The facade the settings page and the connect event use
# ---------------------------------------------------------------------------------------------


def _numeric_version(text: object) -> tuple[int, ...] | None:
    """The numeric parts of a firmware version such as ``1.6.2-maipai.1`` (the suffix after ``-`` or ``+`` is ignored); None when it is not a version."""
    found = re.fullmatch(r"[vV]?(\d+(?:\.\d+)*)(?:[-+].*)?", text.strip()) if isinstance(text, str) else None
    return tuple(int(part) for part in found.group(1).split(".")) if found else None


def fw_older(unit: str, expected: str) -> bool:
    """True only when both versions parse and the unit's numeric parts are below ``expected``'s; a missing or unparseable version means False (no line)."""
    have, want = _numeric_version(unit), _numeric_version(expected)
    if have is None or want is None:
        return False
    width = max(len(have), len(want))
    return have + (0,) * (width - len(have)) < want + (0,) * (width - len(want))


class UnitExtras:
    """Reactions, clock, network test and unit details for every unit, through the unit's own tools."""

    def __init__(
        self,
        call: Callable[..., object],
        *,
        reactions: ReactionStore | None = None,
        clock: ClockStore | None = None,
        now: Callable[[], float] = time.time,
        local_zone: Callable[[], str | None] = guess_zone,
        timeout: float = 6.0,
        link_secure: Callable[[str], bool] | None = None,
        host_tailnet: Callable[[], str | None] = host_tailnet_address,
        link_key: Callable[[str], bytes | None] | None = None,
        link_key_clear: Callable[[str], bool] | None = None,
    ) -> None:
        self._tool = _Tools(call, timeout)
        self._sealed_seen: dict[str, tuple[float, bool]] = {}
        self._link_key = link_key  # the host's pairing key K for a unit (read only, never shown or logged)
        self._link_key_clear = link_key_clear  # drops only the host's copy of K for a unit (PairingStore.clear_link_key)
        self._pair_window: dict[str, float] = {}  # unit id -> when the six digits on the unit's screen stop working (from its pairing {waiting, expires_s} or the link_pair_waiting event)
        self._pair_started: dict[str, float] = {}  # unit id -> when Pair now succeeded; while the window is open the host key is never judged stale
        self._host_tailnet = host_tailnet
        self._link_secure = link_secure
        self.reactions = reactions or ReactionStore()
        self.clock = clock or ClockStore()
        self._now = now
        self._local_zone = local_zone

    # ---- word reactions ----

    def reactions_view(self, unit_id: str) -> dict[str, Any]:
        saved = self.reactions.get(unit_id)
        rows = saved if saved is not None else default_reactions()
        return {
            "unit": unit_id,
            "builtin": saved is None,
            "rows": [r.to_json() for r in rows],
            "text": reactions_to_text(rows),
            "choices": {
                "face": list(REACT_FACES),
                "sound": list(REACT_SOUNDS),
                "dance": list(REACT_DANCES),
            },
            "limits": {"rows": REACT_MAX, "phrase": [REACT_MIN_PHRASE, REACT_MAX_PHRASE]},
            "problem": self.reactions.problem,
        }

    def save_reactions(
        self, unit_id: str, body: Mapping[str, Any], lang: str | None = None
    ) -> dict[str, Any]:
        """Check, save and push. ``body`` has ``rows`` (a list) or ``text`` (one reaction per line)."""
        if not unit_id:
            raise ExtrasError(say(lang, "no_unit"))
        rows = (
            reactions_from_text(str(body["text"]), lang)
            if "text" in body
            else clean_reactions(body.get("rows"), lang)
        )
        self.reactions.set(unit_id, rows)
        return {"ok": True, **self._push_reactions(unit_id, rows, lang)}

    def reset_reactions(self, unit_id: str, lang: str | None = None) -> dict[str, Any]:
        if not unit_id:
            raise ExtrasError(say(lang, "no_unit"))
        self.reactions.reset(unit_id)
        try:
            reply = self._tool(unit_id, "self.reaction.reset", {})
        except BodyLost:
            return {"ok": True, "pushed": False, "message": say(lang, "offline")}
        if reply.get("ok") is False:
            raise ExtrasError(say(lang, "refused", why=str(reply.get("error", "no reason given"))))
        return {"ok": True, "pushed": True, "message": ""}

    def _push_reactions(
        self, unit_id: str, rows: list[Reaction], lang: str | None
    ) -> dict[str, Any]:
        try:
            reply = self._tool(
                unit_id,
                "self.reaction.set_table",
                {"table": json.dumps([r.to_wire() for r in rows])},
            )
        except BodyLost:
            return {"pushed": False, "message": say(lang, "offline")}
        if reply.get("ok") is False:
            raise ExtrasError(say(lang, "refused", why=str(reply.get("error", "no reason given"))))
        return {"pushed": True, "message": ""}

    # ---- clock and zone ----

    def clock_view(self, unit_id: str) -> dict[str, Any]:
        saved = self.clock.get(unit_id)
        guess = self._local_zone()
        return {
            "unit": unit_id,
            "zone": saved or guess or "utc",
            "saved": saved is not None,
            "guess": guess,
            "zones": [{"id": i, "label": label} for i, label in ZONES],
        }

    def save_zone(self, unit_id: str, zone: object, lang: str | None = None) -> dict[str, Any]:
        if not unit_id:
            raise ExtrasError(say(lang, "no_unit"))
        if zone not in ZONE_IDS:
            raise ExtrasError(say(lang, "zone", value=zone))
        self.clock.set(unit_id, str(zone))
        return {"ok": True, **self._push_clock(unit_id, lang)}

    def set_clock_now(self, unit_id: str, lang: str | None = None) -> dict[str, Any]:
        """The page's button: set the unit's clock and zone from this computer."""
        if not unit_id:
            raise ExtrasError(say(lang, "no_unit"))
        result = self._push_clock(unit_id, lang)
        if result.get("pushed"):
            result["message"] = say(lang, "clock_set")
        return {"ok": True, **result}

    def _push_clock(self, unit_id: str, lang: str | None) -> dict[str, Any]:
        zone = self.clock.get(unit_id) or self._local_zone()
        try:
            if zone:
                reply = self._tool(unit_id, "self.clock.set_zone", {"zone": zone})
                if reply.get("ok") is False:
                    raise ExtrasError(
                        say(lang, "refused", why=str(reply.get("error", "no reason given")))
                    )
            reply = self._tool(unit_id, "self.clock.set", {"epoch": int(self._now())})
        except BodyLost:
            return {"pushed": False, "message": say(lang, "offline")}
        if reply.get("ok") is False:
            raise ExtrasError(say(lang, "refused", why=str(reply.get("error", "no reason given"))))
        return {"pushed": True, "message": "", "zone": zone, "local": reply.get("local", "")}

    # ---- time source (System > Time) ----

    _time_probe: Callable[[str], dict[str, Any]] = staticmethod(time_probe)  # the SNTP test of a server, measured from this computer (a test swaps it)

    def _time_check(self, value: object, lang: str | None) -> str:
        """The source as it will be saved and sent, or the plain sentence for what is wrong with it (the unit never has to refuse)."""
        try:
            return check_source(value)
        except SourceError as error:
            raise ExtrasError(say(lang, {"empty": "time_empty", "too_long": "time_too_long"}.get(error.code, "time_bad"))) from None

    def _time_supported(self, unit_id: str) -> bool | None:
        """True when the robot has the feature word (in the features of its version) or answers its time status; False for old firmware; None when it is not connected."""
        try:
            features = self._tool(unit_id, "self.version.get", {}).get("features")
            if (isinstance(features, Mapping) and features.get(TIME_FEATURE) is True) or (isinstance(features, (list, tuple)) and TIME_FEATURE in features):
                return True
            return self._tool(unit_id, TIME_STATUS, {}).get("ok") is True
        except BodyLost:
            return None

    @staticmethod
    def _ago(seconds: int, lang: str | None) -> str:
        for limit, one, many, size in ((60, "time_ago_second", "time_ago_seconds", 1), (3600, "time_ago_minute", "time_ago_minutes", 60), (86400, "time_ago_hour", "time_ago_hours", 3600), (None, "time_ago_day", "time_ago_days", 86400)):
            if limit is None or seconds < limit:
                n = max(0, seconds) // size
                return say(lang, one if n == 1 and one else many, n=n)
        return ""

    def time_view(self, unit_id: str, lang: str | None = None) -> dict[str, Any]:
        """What the Time page shows for one robot: the saved choice, whether the robot can change it, its status and one plain line."""
        saved = self.clock.get_source(unit_id)
        supported = self._time_supported(unit_id)
        status: dict[str, Any] | None = None
        if supported:
            try:
                reply = self._tool(unit_id, TIME_STATUS, {})
            except BodyLost:
                reply = {}
            status = reply if reply.get("ok") is True else None
        source = saved or (status or {}).get("source") or TIME_HOST
        if not isinstance(source, str):
            source = TIME_HOST
        if supported is False:
            state, line = "unsupported", say(lang, "time_old_firmware")
        elif supported is None:
            state, line = "offline", say(lang, "time_offline")
        else:
            state, line = self._time_line(source, status or {}, lang)
        return {
            "unit": unit_id,
            "source": source,
            "saved": saved is not None,
            "supported": supported,
            "state": state,
            "line": line,
            "age_s": (status or {}).get("last_sync_age_s"),
            "offset_ms": (status or {}).get("offset_ms"),
            "servers": [{"address": address, "title": title} for address, title in TIME_POPULAR],
        }

    def _time_line(self, source: str, status: Mapping[str, Any], lang: str | None) -> tuple[str, str]:
        age, offset, error = status.get("last_sync_age_s"), status.get("offset_ms"), status.get("error")
        synced = isinstance(age, (int, float)) and not isinstance(age, bool) and isinstance(offset, (int, float)) and not isinstance(offset, bool)
        if source == TIME_HOST:
            line = say(lang, "time_host")
            if synced:
                line += " " + say(lang, "time_synced", ago=self._ago(int(age), lang), ms=abs(int(offset))) + "."
            return "host", line
        if error == "network_down":
            return "network_down", say(lang, "time_network_down")
        if error == "no_reply" and not synced:
            return "no_reply", say(lang, "time_no_reply")
        if not synced:
            return "not_yet", say(lang, "time_not_yet")
        stale = error == "stale"
        return ("stale" if stale else "synced"), say(lang, "time_stale" if stale else "time_synced", ago=self._ago(int(age), lang), ms=abs(int(offset)))

    def save_time_source(self, unit_id: str, source: object, lang: str | None = None) -> dict[str, Any]:
        """Check the choice with the firmware's own rule, send it, and keep it. A refusal by the robot is not kept; a robot that is off or too old keeps the choice."""
        if not unit_id:
            raise ExtrasError(say(lang, "no_unit"))
        name = self._time_check(source, lang)
        try:
            reply = self._tool(unit_id, TIME_SET_SOURCE, {"source": name})
        except BodyLost:
            self.clock.set_source(unit_id, name)
            return {"ok": True, "pushed": False, "source": name, "message": say(lang, "time_offline")}
        error = str(reply.get("error", ""))
        if reply.get("ok") is False and error.startswith("Unknown tool"):
            self.clock.set_source(unit_id, name)
            return {"ok": True, "pushed": False, "source": name, "message": say(lang, "time_old_firmware")}
        if reply.get("ok") is False:
            known = {"source_empty": "time_empty", "source_too_long": "time_too_long", "source_bad_character": "time_bad_character", "source_not_an_address": "time_bad", "source_not_saved": "time_not_saved"}
            raise ExtrasError(say(lang, known[error]) if error in known else say(lang, "refused", why=error or "no reason given"))
        self.clock.set_source(unit_id, name)
        return {"ok": True, "pushed": True, "source": name, "message": ""}

    def time_test(self, unit_id: str, source: object, lang: str | None = None) -> dict[str, Any]:
        """The Test button: one SNTP question from this computer to the server (the saved one when none is sent) and a plain answer. Needs no robot."""
        chosen = source if isinstance(source, str) and source.strip() else (self.clock.get_source(unit_id) if unit_id else None) or TIME_HOST
        name = self._time_check(chosen, lang)
        if name == TIME_HOST:
            return {"ok": True, "server": name, "message": say(lang, "time_test_host")}
        result = self._time_probe(name)
        if result.get("ok") is True:
            offset = int(result["offset_ms"])  # the server's time minus this computer's: below zero means this computer is ahead
            key = "time_test_same" if offset == 0 else "time_test_ahead" if offset < 0 else "time_test_behind"
            return {"ok": True, "server": name, "offset_ms": offset, "message": say(lang, key, ms=abs(offset), server=name)}
        key = {"not_found": "time_test_not_found", "bad_reply": "time_test_bad_reply"}.get(str(result.get("error")), "time_test_no_answer")
        return {"ok": False, "server": name, "message": say(lang, key)}

    def _sync_time_source(self, unit_id: str) -> None:
        """On connect: a saved choice the robot does not report yet goes to it. No saved choice, old firmware or a robot that already has it: nothing is sent."""
        saved = self.clock.get_source(unit_id)
        if saved is None:
            return
        reply = self._tool(unit_id, TIME_GET_SOURCE, {})
        if reply.get("ok") is not True or reply.get("source") == saved:
            return  # old firmware answers Unknown tool: not on this robot yet
        self._tool(unit_id, TIME_SET_SOURCE, {"source": saved})

    # ---- network test and details ----

    def network_test(self, unit_id: str, lang: str | None = None) -> dict[str, Any]:
        """The unit's own check, in plain words. A unit that cannot be asked says so and what to do."""
        if not unit_id:
            raise ExtrasError(say(lang, "no_unit"))
        try:
            reply = self._tool(unit_id, "self.network.test", {})
        except BodyLost:
            return {
                "ok": False,
                "summary": say(lang, "unreachable"),
                "fix": say(lang, "unreachable"),
                "steps": [],
            }
        if reply.get("ok") is not True:
            return {
                "ok": False,
                "summary": say(lang, "old_firmware", what="the network test"),
                "fix": say(lang, "old_firmware", what="the network test"),
                "steps": [],
            }
        return reply

    def details(self, unit_id: str, lang: str | None = None) -> dict[str, Any]:
        if not unit_id:
            raise ExtrasError(say(lang, "no_unit"))
        try:
            reply = self._tool(unit_id, "self.version.get", {})
        except BodyLost:
            return {"ok": False, "error": say(lang, "unreachable")}
        if reply.get("ok") is not True:
            return {"ok": False, "error": say(lang, "old_firmware", what="the details page")}
        return reply

    def firmware_view(self, unit_id: str, last_version: str | None, expected: str, lang: str | None = None) -> dict[str, Any]:
        """The firmware row of the dashboard: version, build number and image kind as the unit's details reply carries them.

        A unit that cannot be asked still shows the version it last reported (``last_version``) with no build and no kind. ``older`` is true only when both
        versions are known and the unit's is below ``expected`` (the unit version of the newest image in the release folder, ``""`` on a host with none; see ``fw_older``)."""
        if not unit_id:
            raise ExtrasError(say(lang, "no_unit"))
        reply = self.details(unit_id, lang)
        version = reply.get("version") if reply.get("ok") is True else None
        if not isinstance(version, str) or not version:
            version = last_version if isinstance(last_version, str) and last_version else ""
        build = reply.get("fw_build") if reply.get("ok") is True else None
        kind = reply.get("image_kind") if reply.get("ok") is True else None
        return {
            "ok": True,
            "version": version,
            "build": build if isinstance(build, int) and not isinstance(build, bool) else None,
            "image_kind": kind if isinstance(kind, str) else "",
            "expected": expected,
            "older": fw_older(version, expected),
        }

    # ---- travel key (firmware TN01 to TN06): the unit joins the private network from another Wi-Fi ----

    def key_link_ok(self, unit_id: str) -> bool:
        """True only when the unit's live link is the encrypted one. Unknown or failing counts as plain."""
        if self._link_secure is None:
            return False
        try:
            return self._link_secure(unit_id) is True
        except Exception:
            return False

    def travel_view(self, unit_id: str, lang: str | None = None) -> dict[str, Any]:
        """What the unit says about Tailscale, in plain fields. The key is never part of the answer."""
        if not unit_id:
            raise ExtrasError(say(lang, "no_unit"))
        try:
            reply = self._tool(unit_id, "self.tailnet.status", {})
        except BodyLost:
            return {"ok": False, "available": None, "error": say(lang, "unreachable")}
        if reply.get("ok") is False or ("state" not in reply and "enabled" not in reply):
            return {"ok": False, "available": False, "error": say(lang, "old_firmware", what="Tailscale")}
        shown = {k: v for k, v in reply.items() if k not in {"key", "authkey", "auth_key", "ok"}}
        state = str(shown.get("state", "off"))
        phase = {"connected": "connected", "connecting": "connecting", "registering": "connecting", "reconnecting": "connecting", "error": "error", "waiting_wifi": "waiting", "idle": "waiting"}.get(state, "off")
        if not shown.get("enabled") and phase == "waiting":
            phase = "off"
        if shown.get("compiled") is False:
            phase = "off"
        last = "refusal" if shown.get("refusal") else ("key" if phase == "error" and not shown.get("joined") else ("error" if phase == "error" else ""))
        host = self._host_tailnet_fields(shown, lang)
        key_ok = self.key_link_ok(unit_id)
        sealed = self._sealed_supported(unit_id, shown) and shown.get("compiled") is not False
        pairing = self.pairing_state(unit_id, lang, status=reply)
        paired = sealed and pairing["state"] == "paired"  # the key field needs the unit's word and this host's key, not an old record
        shown["sealed_key"] = sealed
        return {
            "ok": True,
            "available": shown.get("compiled") is not False,
            **shown,
            **host,
            "sealed_paired": paired,
            "pairing": pairing,
            "away": self._away_view(shown, host, key_ok, lang, sealed=sealed, paired=paired),
            "phase": phase,
            "route": shown.get("route", "home"),
            "last_error": last,
            "key_ok": key_ok,
            "key_note": "" if key_ok else say(lang, "travel_plain_link"),
            "ready_to_use": bool(shown.get("key_saved") or shown.get("joined")) and bool(shown.get("peer_saved")),
        }

    @staticmethod
    def _away_view(shown: Mapping[str, Any], host: Mapping[str, str], key_ok: bool, lang: str | None, *, sealed: bool = False, paired: bool = False) -> dict[str, Any]:
        """The words of the Away from home page in the page language: three numbered steps, the live status lines, the waiting line and, only on a plain link, why the key is not sent from the dashboard."""
        key_saved, joined = shown.get("key_saved") is True, shown.get("joined") is True
        ip = shown.get("ip") if isinstance(shown.get("ip"), str) else ""
        if key_saved:
            key_line = say(lang, "away_yes")
        elif joined:
            key_line = say(lang, "away_erased")
        else:
            key_line = say(lang, "away_no")
        live = [
            {"label": say(lang, "away_l_key"), "value": key_line},
            {"label": say(lang, "away_l_joined"), "value": say(lang, "away_yes" if joined else "away_no")},
            {"label": say(lang, "away_l_ip"), "value": ip.strip() or say(lang, "away_none_yet")},
            {"label": say(lang, "away_l_route"), "value": say(lang, "away_route_private" if shown.get("route") == "private" else "away_route_home")},
        ]
        return {
            "steps": [
                {
                    "title": say(lang, "away_t1"),
                    "lines": [say(lang, "away_s1"), say(lang, "away_o1"), say(lang, "away_o2"), say(lang, "away_o3")],
                    "button": say(lang, "away_get"),
                    "link": _TAILSCALE_KEYS_URL,
                },
                {"title": say(lang, "away_t2"), "lines": [host.get("host_tailnet_note", "")]},
                {"title": say(lang, "away_t3"), "lines": [say(lang, "away_s3a"), say(lang, "away_s3b"), say(lang, "away_s3c")], "picture": say(lang, "away_pic")},
            ],
            "key_label": say(lang, "away_key_label"),
            "send": say(lang, "away_send"),
            "key_first": say(lang, "away_key_first"),
            "live_title": say(lang, "away_live"),
            "live": live,
            "can_switch": key_saved or joined,
            "waiting": say(lang, "away_waiting"),
            "key_off": [] if (key_ok or sealed) else [say(lang, "away_key_off1"), say(lang, "away_key_off2")],
            "send_sealed": say(lang, "away_send_sealed"),
            "sealed_note": say(lang, "away_sealed_note") if sealed and paired else "",
            "sealed_unpaired": say(lang, "seal_unpaired_host") if sealed and not paired else "",
        }

    def _host_tailnet_fields(self, shown: Mapping[str, Any], lang: str | None) -> dict[str, str]:
        """This computer's own Tailscale address, with the page lines in the user's language.

        Read locally only. A saved address that differs is shown next to the found one; it is never replaced
        without the user pressing the one button."""
        try:
            found = self._host_tailnet() or ""
        except Exception:
            found = ""
        if not isinstance(found, str) or not _TAILNET_ADDR.match(found):
            found = ""
        saved = shown.get("peer") if shown.get("peer_saved") is not False else ""
        saved = saved.strip() if isinstance(saved, str) else ""
        if not found:
            state, note, button = "none", say(lang, "tailnet_none"), ""
        elif saved and saved == found:
            state, note, button = "same", say(lang, "tailnet_same", found=found), ""
        elif saved:
            state, note, button = "differs", say(lang, "tailnet_differs", saved=saved, found=found), say(lang, "tailnet_use", found=found)
        else:
            state, note, button = "found", say(lang, "tailnet_found", found=found), say(lang, "tailnet_save")
        return {"host_tailnet_address": found, "host_tailnet_state": state, "host_tailnet_note": note, "host_tailnet_button": button}

    def travel_set(
        self, unit_id: str, values: Mapping[str, Any], lang: str | None = None
    ) -> dict[str, Any]:
        """Send the Tailscale key (``key``), the hub's address (``peer``), on or off (``enabled``) or ``forget``.

        The host never stores the key and never echoes it."""
        if not unit_id:
            raise ExtrasError(say(lang, "no_unit"))
        key = values.get("key")
        peer = values.get("peer")
        arguments: dict[str, object] = {}
        forget = values.get("forget") is True
        if not forget and isinstance(key, str) and key.strip() and not self.key_link_ok(unit_id):
            raise ExtrasError(say(lang, "travel_plain_link"))
        if forget:
            arguments["forget"] = True
        else:
            if isinstance(key, str) and key.strip():
                if not _TRAVEL_KEY.match(key.strip()):
                    raise ExtrasError(say(lang, "travel_key"))
                arguments["key"] = key.strip()
                arguments["enabled"] = True
            if isinstance(peer, str) and peer.strip():
                if not _TAILNET_ADDR.match(peer.strip()):
                    raise ExtrasError(say(lang, "travel_peer"))
                arguments["peer"] = peer.strip()
                arguments.setdefault("enabled", True)
            if isinstance(values.get("enabled"), bool):
                arguments["enabled"] = values["enabled"]
            if not arguments:
                raise ExtrasError(say(lang, "travel_nothing"))
        try:
            reply = self._tool(unit_id, "self.tailnet.set", arguments)
        except BodyLost:
            raise ExtrasError(say(lang, "unreachable")) from None
        if reply.get("ok") is False:
            why = str(reply.get("error", "no reason given"))
            table = {"bad_key": "travel_bad_key", "bad_address": "travel_peer", "not_compiled": "travel_not_built", "running_restart_first": "travel_running"}
            if why in table:
                raise ExtrasError(say(lang, table[why]))
            if "nknown tool" in why:
                raise ExtrasError(say(lang, "old_firmware", what="Tailscale"))
            raise ExtrasError(say(lang, "refused", why=why.replace(str(key or "\0"), "the key")))
        if forget:
            return {"ok": True, "message": say(lang, "travel_forgot")}
        if "key" in arguments or "peer" in arguments:
            return {"ok": True, "message": say(lang, "travel_saved")}
        return {"ok": True, "message": ""}

    # ---- the encrypted link is a setting of the unit (firmware SF128), switched by a user-only tool ----

    def link_set_encrypted(self, unit_id: str, enabled: bool, lang: str | None = None) -> dict[str, Any]:
        """Ask the unit to switch its encrypted link on or off with self.link.set_encrypted and wait for its ok.

        Raises ExtrasError in plain words when the unit is not connected, does not know the tool (older firmware),
        refuses or gives no answer. The caller changes the host policy only after this returns."""
        if not unit_id:
            raise ExtrasError(say(lang, "no_unit"))
        try:
            reply = self._tool(unit_id, "self.link.set_encrypted", {"enabled": bool(enabled)})
        except BodyLost:
            raise ExtrasError(say(lang, "unreachable")) from None
        if reply.get("ok") is True:
            return {"ok": True, "enabled": bool(enabled)}
        why = str(reply.get("error") or "").strip()
        if "nknown tool" in why:
            raise ExtrasError(say(lang, "old_firmware", what="the encrypted link switch"))
        raise ExtrasError(say(lang, "refused", why=why[:120] or "it gave no answer"))

    # ---- the pairing truth: the unit says it holds a key AND this host holds K ----

    def pairing_state(self, unit_id: str, lang: str | None = None, *, status: Mapping[str, Any] | None = None) -> dict[str, Any]:
        """One answer for the Get started tick, the Away tab and the Network pairing row.

        ``state`` is ``paired`` (the unit holds a pairing key and so does this host), ``unit_unpaired`` (the unit says it holds none, whatever old record this host
        keeps), ``host_unpaired`` (the unit holds one, this host does not) or ``unknown`` (the unit could not be asked). Only ``paired`` ticks. ``status`` is a
        self.tailnet.status reply the caller already has, so the unit is not asked twice. The key itself is never in the answer."""
        host_has = self._pairing_key(unit_id) is not None
        unit_has = self._unit_holds_key(unit_id, status, host_has)
        notice = ""
        if unit_has is True:
            self._pair_started.pop(unit_id, None)  # the result is in
            self._pair_window.pop(unit_id, None)
        elif unit_has is False and host_has and self._drop_stale_key(unit_id):
            host_has, notice = False, say(lang, "pair_lost_key")
        if unit_has is None:
            state = "unknown"
        elif unit_has and host_has:
            state = "paired"
        elif unit_has:
            state = "host_unpaired"
        else:
            state = "unit_unpaired"
        needs = state in {"unit_unpaired", "host_unpaired"}
        line = {"unknown": say(lang, "pair_offline"), "unit_unpaired": say(lang, "pair_unit_unpaired"), "host_unpaired": say(lang, "pair_host_unpaired")}.get(state, "")
        return {
            "ok": True,
            "state": state,
            "tick": state == "paired",
            "status": say(lang, {"paired": "pair_paired", "unknown": "pair_offline"}.get(state, "pair_not_paired")),
            "line": line,
            "button": say(lang, "pair_button") if needs else "",
            "digits": say(lang, "pair_digits"),
            "after_approve": say(lang, "pair_after_approve"),
            "waiting": say(lang, "pair_waiting"),
            "too_long": say(lang, "pair_too_long"),
            "keep_s": PAIR_KEEP_S,
            "total_s": PAIR_TOTAL_S,
            "running": self._pairing_running(unit_id),
            "unit_waiting": self._pair_left(unit_id) > 0 and unit_has is not True,  # the digits are on the robot's screen now
            "expires_s": 0 if unit_has is True else self._pair_left(unit_id),  # seconds left to type them
            "notice": notice,
            "forget_button": say(lang, "pair_forget_button"),
            "can_forget": unit_has is True and state != "paired",  # the robot holds a key this computer lacks: the way out is to erase it
            "forget_ask": say(lang, "pair_forget_ask"),
            "unit_paired": unit_has,
            "host_has_key": host_has,
        }

    def _note_pair_window(self, unit_id: str, pairing: object) -> None:
        """Keep the unit's ``pairing {waiting, expires_s}`` (self.tailnet.status, firmware b130) as a deadline. A clear waiting:false ends the window; anything else is ignored."""
        if not isinstance(pairing, Mapping) or not isinstance(pairing.get("waiting"), bool):
            return
        left = pairing.get("expires_s")
        if pairing["waiting"] and isinstance(left, (int, float)) and not isinstance(left, bool) and left > 0:
            self._pair_window[unit_id] = self._now() + float(left)
        elif not pairing["waiting"]:
            self._pair_window.pop(unit_id, None)

    def _pair_left(self, unit_id: str) -> int:
        """Whole seconds left in the unit's pairing window, 0 when none is open."""
        deadline = self._pair_window.get(unit_id)
        if deadline is None:
            return 0
        left = int(deadline - self._now() + 0.5)
        if left <= 0:
            self._pair_window.pop(unit_id, None)
            return 0
        return left

    def _pairing_running(self, unit_id: str) -> bool:
        """True from a good Pair now until the result or 330 seconds, whichever comes first."""
        started = self._pair_started.get(unit_id)
        if started is None:
            return False
        if self._now() - started < PAIR_TOTAL_S:
            return True
        self._pair_started.pop(unit_id, None)
        return False

    def _drop_stale_key(self, unit_id: str) -> bool:
        """Remove this host's copy of K after the unit clearly said it holds none. Never while a pairing runs: the host holds the new K from the approval until
        the owner taps Keep on the robot. Returns whether a key was removed."""
        if self._link_key_clear is None or self._pairing_running(unit_id):
            return False
        try:
            return self._link_key_clear(unit_id) is True
        except Exception:
            logger.warning("The stale pairing key of a unit could not be removed from this computer.")
            return False

    def note_link_event(self, unit_id: str, extra: Mapping[str, Any] | None) -> None:
        """The unit's link_paired event ({paired, link_encrypted}) or link_pair_waiting event ({waiting, expires_s}). paired:true ends a running pairing; paired:false drops a stale host key; waiting opens or closes the countdown the dashboard shows. Anything else is ignored."""
        if unit_id and isinstance(extra, Mapping) and "waiting" in extra:  # link_pair_waiting {waiting, expires_s}: the six digits are on the robot (or no longer)
            self._note_pair_window(unit_id, extra)
            return
        paired = (extra or {}).get("paired")
        if not unit_id or not isinstance(paired, bool):
            return
        if paired:
            self._pair_started.pop(unit_id, None)
        else:
            self._drop_stale_key(unit_id)

    def _unit_holds_key(self, unit_id: str, status: Mapping[str, Any] | None, host_has: bool) -> bool | None:
        """True or False when the unit says whether it holds a pairing key, None when it cannot be asked.

        The unit's own ``paired`` field in self.tailnet.status wins. Firmware that leaves it out but has the sealed-key tools is asked for a challenge: a
        ``not_paired`` answer means no key, any other answer means a key. A unit that can say neither way gets the benefit of the doubt only when this host holds K."""
        try:
            reply = status if status is not None else self._tool(unit_id, "self.tailnet.status", {})
            self._note_pair_window(unit_id, reply.get("pairing"))
            if isinstance(reply.get("paired"), bool):
                return bool(reply["paired"])
            if reply.get("ok") is not False and self._sealed_supported(unit_id, reply):
                probe = self._tool(unit_id, "self.tailnet.seal_challenge", {})
                if probe.get("ok") is True:
                    return True
                if str(probe.get("error") or "") == "not_paired":
                    return False
        except BodyLost:
            return None
        return host_has

    def pair_start(self, unit_id: str, lang: str | None = None, url: object = None) -> dict[str, Any]:
        """Ask the unit to start the exchange (its user-only tool self.link.pair). The answer is {ok:true} with no digits: the unit shows six digits on its own screen
        and this host takes them at /api/stackchan/pairings/code-entry. ``url`` is optional and must be plain ws://; without it the unit uses its saved server address."""
        if not unit_id:
            raise ExtrasError(say(lang, "no_unit"))
        args: dict[str, object] = {}
        if url not in (None, ""):
            if not isinstance(url, str) or not url.strip().startswith("ws://"):
                raise ExtrasError(say(lang, "pair_bad_url"))
            args["url"] = url.strip()
        try:
            reply = self._tool(unit_id, "self.link.pair", args)
        except BodyLost:
            raise ExtrasError(say(lang, "unreachable")) from None
        if reply.get("ok") is True:
            self._pair_started[unit_id] = self._now()
            return {"ok": True, "message": say(lang, "pair_digits")}
        why = str(reply.get("error") or "").strip()
        raise self._pair_refusal(why, lang, str(reply.get("code") or ""))

    def pair_forget(self, unit_id: str, lang: str | None = None) -> dict[str, Any]:
        """Ask the unit to erase its pairing key (its user-only tool self.link.forget). Only after the unit answers ok does this host drop its own copy, so the
        host never keeps K while the unit has none, and never drops it while the unit still has one."""
        if not unit_id:
            raise ExtrasError(say(lang, "no_unit"))
        try:
            reply = self._tool(unit_id, "self.link.forget", {})
        except BodyLost:
            raise ExtrasError(say(lang, "unreachable")) from None
        if reply.get("ok") is not True:
            raise self._pair_refusal(str(reply.get("error") or "").strip(), lang, str(reply.get("code") or ""))
        self._pair_started.pop(unit_id, None)
        if self._link_key_clear is not None and self._pairing_key(unit_id) is not None:
            try:
                cleared = self._link_key_clear(unit_id) is True
            except Exception:
                cleared = False
            if not cleared:
                raise ExtrasError(say(lang, "pair_forget_host_failed"))
        return {"ok": True, "message": say(lang, "pair_forgot")}

    @staticmethod
    def _pair_refusal(why: str, lang: str | None, code: str = "") -> ExtrasError:
        """The unit's own words for a refused start or forget, as one plain sentence that says what to do.

        Firmware b130 sends a `code` (locked, already_paired, bad_address, already_running, no_key, no_connection): it wins over the text."""
        by_code = {"locked": "pair_locked", "already_running": "pair_running", "bad_address": "pair_bad_address", "no_key": "pair_no_key", "no_connection": "pair_no_connection"}
        if code == "already_paired":
            return ExtrasError(say(lang, "pair_has_key"), code="has_key")
        if code in by_code:
            return ExtrasError(say(lang, by_code[code]))
        low = why.lower()
        if "nknown tool" in why:
            return ExtrasError(say(lang, "pair_old_firmware"))
        if "locked" in low:
            return ExtrasError(say(lang, "pair_locked"))
        if "already running" in low:
            return ExtrasError(say(lang, "pair_running"))
        if "link key" in low or "has_key" in low or "already_paired" in low:  # "the unit already holds a link key: erase it on the unit first"
            return ExtrasError(say(lang, "pair_has_key"), code="has_key")
        if "ws://" in low:
            return ExtrasError(say(lang, "pair_bad_address"))
        if "no key could be made" in low:
            return ExtrasError(say(lang, "pair_no_key"))
        if "no connection" in low:
            return ExtrasError(say(lang, "pair_no_connection"))
        return ExtrasError(say(lang, "refused", why=why[:120] or "it gave no answer"))

    # ---- sealed travel key: the key is sealed with the pairing key K, so a plain link may carry it ----

    def _pairing_key(self, unit_id: str) -> bytes | None:
        """The host's pairing key K for this unit, or None (not paired, no pairing store, an unreadable file, a key of the wrong size).

        K is used only to seal and is never logged, shown or returned."""
        if self._link_key is None:
            return None
        try:
            found = self._link_key(unit_id)
        except Exception:
            return None
        return bytes(found) if isinstance(found, (bytes, bytearray)) and len(found) == tailnet_seal.KEY_BYTES else None

    def _sealed_supported(self, unit_id: str, shown: Mapping[str, Any]) -> bool:
        """True only when the unit says ``sealed_key: true`` in its Tailscale status, or lists ``sealed_key`` in the features of its version."""
        if "sealed_key" in shown:
            return shown.get("sealed_key") is True
        cached = self._sealed_seen.get(unit_id)
        if cached is not None and self._now() - cached[0] < 60:  # the Away page refreshes every 10 s: ask the version at most once a minute
            return cached[1]
        try:
            features = self._tool(unit_id, "self.version.get", {}).get("features")
        except BodyLost:
            return False
        found = isinstance(features, (list, tuple)) and "sealed_key" in features
        self._sealed_seen[unit_id] = (self._now(), found)
        return found

    def travel_seal(self, unit_id: str, key: object, lang: str | None = None, peer: object = None) -> dict[str, Any]:
        """Seal the Tailscale key with the pairing key and send it with the unit's two sealed-key tools.

        The key is held for this one request, written into a bytearray that is zeroed after the send, and never logged,
        stored, echoed or put in an error. (Python cannot promise that no other copy is left in memory: the page's own
        text of the key lives until the request ends.) Without a pairing key nothing is sent."""
        if not unit_id:
            raise ExtrasError(say(lang, "no_unit"))
        if not isinstance(key, str) or not key.strip():
            raise ExtrasError(say(lang, "away_key_first"))
        link_key = self._pairing_key(unit_id)
        if link_key is None:
            raise ExtrasError(say(lang, "seal_unpaired_host"))
        buf = bytearray(key.strip().encode("utf-8", "replace"))
        key = None  # drop this reference at once; the caller's own copy ends with its request
        try:
            if not tailnet_seal.key_ok(buf):
                raise ExtrasError(say(lang, "seal_bad_key"))
            peer_arg = self._seal_peer(unit_id, peer, lang)
            try:
                restart = tailnet_seal.send_sealed_key(lambda name, args: self._tool(unit_id, name, args), buf, link_key, peer=peer_arg)
            except BodyLost:
                raise ExtrasError(say(lang, "unreachable")) from None
            except tailnet_seal.SealRefused as refused:
                raise ExtrasError(self._seal_words(refused, lang)) from None
        finally:
            for i in range(len(buf)):
                buf[i] = 0
            del buf, link_key
        if restart:
            return {"ok": True, "restart": True, "message": say(lang, "seal_restart")}
        return {"ok": True, "restart": False, "message": self._seal_status_line(unit_id, lang)}

    def _seal_peer(self, unit_id: str, peer: object, lang: str | None) -> str:
        """The hub address to send with the key: the one the person typed, else this computer's own 100.x address when the unit has none saved, else nothing."""
        if isinstance(peer, str) and peer.strip():
            if not _TAILNET_ADDR.match(peer.strip()):
                raise ExtrasError(say(lang, "travel_peer"))
            return peer.strip()
        try:
            status = self._tool(unit_id, "self.tailnet.status", {})
        except BodyLost:
            raise ExtrasError(say(lang, "unreachable")) from None
        if status.get("peer_saved") is True:
            return ""
        shown = self._host_tailnet_fields(status, lang)
        return shown["host_tailnet_address"]

    def _seal_status_line(self, unit_id: str, lang: str | None) -> str:
        """After a send: Joined, Key stored on the robot or Not yet, from the unit's own Tailscale status (the key is never in it)."""
        try:
            status = self._tool(unit_id, "self.tailnet.status", {})
        except BodyLost:
            return say(lang, "seal_stored")
        if status.get("joined") is True:
            return say(lang, "seal_joined")
        return say(lang, "seal_stored" if status.get("key_saved") is True else "seal_not_yet")

    @staticmethod
    def _seal_words(refused: tailnet_seal.SealRefused, lang: str | None) -> str:
        code = refused.code
        table = {
            "not_paired": "seal_not_paired",
            "locked": "seal_locked",
            "no_challenge": "seal_no_challenge",
            "expired": "seal_expired",
            "bad_seal": "seal_bad_seal",
            "bad_key": "seal_bad_key",
            "bad_address": "travel_peer",
            "not_compiled": "travel_not_built",
            "lockout": "seal_lockout",
            "bad_challenge": "seal_bad_reply",
        }
        if code in table:
            return say(lang, table[code])
        if code == "old_firmware":
            return say(lang, "old_firmware", what="sending the key from here")
        return say(lang, "refused", why=refused.detail or "no reason given")

    # ---- games (firmware patch G01) ----

    def games(self, unit_id: str, lang: str | None = None) -> dict[str, Any]:
        """Every game on the unit and its best scores, as data and as lines of plain words for the page."""
        from maipai_body.bodies.stackchan import talk_games
        from maipai_body.bodies.stackchan.games import GameService

        if not unit_id:
            raise ExtrasError(say(lang, "no_unit"))
        service = GameService(
            lambda name, args: self._tool(unit_id, name, args), language=normalize(lang)
        )
        view = service.list(lang)
        # The games the model plays by voice (talk_games.py): a separate group, listed even when the unit's own games are not.
        talk = talk_games.group(lang)
        if view.get("ok") is not True:
            return {"ok": False, "error": view.get("error", ""), "lines": [view.get("error", "")], "talk": talk}
        none = "ninguna todavia" if normalize(lang) == "es" else "none yet"
        lines = []
        for game in view["games"]:
            best = ", ".join(str(n) for n in game["scores"]) or none
            lines.append(f"{game['title']}: {best} {game['unit'] if game['scores'] else ''}".rstrip())
        return {**view, "lines": lines, "talk": talk}

    # ---- the connect event ----

    def sync(self, unit_id: str) -> None:
        """When a unit connects: set its clock and zone, and send the owner's reactions if there are any."""
        try:
            self._push_clock(unit_id, None)
        except (ExtrasError, OSError, TimeoutError):
            logger.debug("clock not sent to unit %s", unit_id[-5:], exc_info=True)
        try:
            self._sync_time_source(unit_id)
        except (BodyLost, ExtrasError, OSError, TimeoutError):
            logger.debug("time source not sent to unit %s", unit_id[-5:], exc_info=True)
        saved = self.reactions.get(unit_id)
        if saved is None:
            return
        try:
            reply = self._tool(unit_id, "self.reaction.get_table", {})
            if (
                reply.get("ok") is True
                and reply.get("builtin") is False
                and _same_rows(reply.get("table"), saved)
            ):
                return
            self._push_reactions(unit_id, saved, None)
        except (BodyLost, ExtrasError, OSError, TimeoutError):
            logger.debug("reactions not sent to unit %s", unit_id[-5:], exc_info=True)


def _same_rows(wire: object, rows: list[Reaction]) -> bool:
    if not isinstance(wire, list) or len(wire) != len(rows):
        return False
    for got, want in zip(wire, rows, strict=True):
        if not isinstance(got, Mapping) or dict(got) != want.to_json():
            return False
    return True


def sync_on_connect(extras: UnitExtras, unit_id: str) -> None:
    """Session listener: never raises."""
    try:
        extras.sync(unit_id)
    except Exception:
        logger.warning(
            "could not send the clock and reactions to unit %s", unit_id[-5:], exc_info=True
        )


def offline_call(*_args: object, **_kwargs: object) -> object:
    raise BodyLost("No unit is connected to this process.")


# ---------------------------------------------------------------------------------------------
# U06: per-person choices
# ---------------------------------------------------------------------------------------------

PEOPLE_MAX = 12
_NAME = re.compile(r"^[^\W_][\w .'-]{0,23}$", re.UNICODE)
_WAKE = re.compile(r"^[A-Za-z0-9 ]{3,24}$")


def person_id(name: str) -> str:
    """A short ASCII id from a name: ``Nova B.`` is ``nova-b``."""
    slug = re.sub(r"[^a-z0-9]+", "-", screen_text(name).lower()).strip("-")
    return slug or "person"


@dataclass(frozen=True)
class Person:
    id: str
    name: str
    color: str = "none"
    caption_size: str = "medium"
    wake_phrase: str = ""

    def to_json(self) -> dict[str, str]:
        return {
            "id": self.id,
            "name": self.name,
            "color": self.color,
            "caption_size": self.caption_size,
            "wake_phrase": self.wake_phrase,
        }


def clean_person(values: Mapping[str, Any], lang: str | None = None) -> Person:
    """A person from the page's fields, every one checked. Raises ``ExtrasError`` or ``FaceError``."""
    values = upgrade_keys(values)  # a people file saved before the spelling change says "colour"
    name = str(values.get("name", "")).strip()
    if not _NAME.match(name):
        raise ExtrasError(say(lang, "person_name"))
    color = str(values.get("color", "none") or "none").strip()
    key = color if color == "none" or not color.startswith("#") else color.lower()
    problem = valid_color(key)
    if problem is not None:
        from maipai_body.faces import _say as face_say

        raise FaceError(face_say(lang, problem, value=color))
    size = str(values.get("caption_size", "medium") or "medium")
    if size not in CAPTION_SIZES:
        from maipai_body.faces import _say as face_say

        raise FaceError(face_say(lang, "caption_size", value=size))
    wake = " ".join(str(values.get("wake_phrase", "") or "").split())
    if wake and not _WAKE.match(wake):
        raise ExtrasError(say(lang, "person_wake"))
    return Person(person_id(str(values.get("id") or name)), name, key, size, wake)


class PeopleStore:
    """The people this unit's owner customizes: a name, a face color, a caption size and a wake phrase."""

    def __init__(self, path: Path | None = None) -> None:
        self._file = _JsonFile(path or _config_dir() / "stackchan-people.json")

    @property
    def problem(self) -> str | None:
        return self._file.problem

    def all(self) -> list[Person]:
        raw = self._file.read().get("people", [])
        people: list[Person] = []
        if isinstance(raw, list):
            for item in raw:
                if isinstance(item, Mapping):
                    try:
                        people.append(clean_person(item))
                    except (ExtrasError, FaceError):
                        continue
        return people[:PEOPLE_MAX]

    def save(self, person: Person, lang: str | None = None) -> list[Person]:
        people = [p for p in self.all() if p.id != person.id]
        if len(people) >= PEOPLE_MAX:
            raise ExtrasError(say(lang, "person_many", max=PEOPLE_MAX))
        people.append(person)
        people.sort(key=lambda p: p.name.lower())
        self._file.write({"people": [p.to_json() for p in people]})
        return people

    def remove(self, pid: str) -> list[Person]:
        people = [p for p in self.all() if p.id != pid]
        self._file.write({"people": [p.to_json() for p in people]})
        return people


def apply_person(
    faces: Any, unit_id: str, person: Person, lang: str | None = None
) -> dict[str, Any]:
    """Keep a person's caption size for a unit. Their color stays the dashboard accent: the face wears its kit recipe's own colors."""
    result = faces.update(unit_id, {"caption_size": person.caption_size}, lang)
    result["message"] = result.get("message") or say(lang, "person_applied", name=person.name)
    return result
