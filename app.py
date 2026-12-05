from flask import Flask, jsonify, render_template, request
from urllib.request import Request, urlopen
import json
import time


# ============================================================
# CONFIGURACIÓN
# ============================================================

app = Flask(__name__)


MONEDAS = {
    "BTC": {
        "binance": "BTCUSDT",
        "coingecko": "bitcoin",
        "icono": "₿"
    },
    "ETH": {
        "binance": "ETHUSDT",
        "coingecko": "ethereum",
        "icono": "Ξ"
    },
    "BNB": {
        "binance": "BNBUSDT",
        "coingecko": "binancecoin",
        "icono": "🟡"
    },
    "SOL": {
        "binance": "SOLUSDT",
        "coingecko": "solana",
        "icono": "◎"
    },
    "XRP": {
        "binance": "XRPUSDT",
        "coingecko": "ripple",
        "icono": "✕"
    },
    "DOGE": {
        "binance": "DOGEUSDT",
        "coingecko": "dogecoin",
        "icono": "Ð"
    },
    "ADA": {
        "binance": "ADAUSDT",
        "coingecko": "cardano",
        "icono": "₳"
    },
    "TRX": {
        "binance": "TRXUSDT",
        "coingecko": "tron",
        "icono": "🔺"
    },
    "AVAX": {
        "binance": "AVAXUSDT",
        "coingecko": "avalanche-2",
        "icono": "🔺"
    },
    "LINK": {
        "binance": "LINKUSDT",
        "coingecko": "chainlink",
        "icono": "🔗"
    },
    "LTC": {
        "binance": "LTCUSDT",
        "coingecko": "litecoin",
        "icono": "Ł"
    },
    "BCH": {
        "binance": "BCHUSDT",
        "coingecko": "bitcoin-cash",
        "icono": "₿"
    },
    "XLM": {
        "binance": "XLMUSDT",
        "coingecko": "stellar",
        "icono": "✦"
    }
}


URL_BINANCE = (
    "https://api.binance.com/api/v3/ticker/bookTicker"
    "?symbol={}"
)

URL_COINGECKO = (
    "https://api.coingecko.com/api/v3/simple/price"
    "?ids={}&vs_currencies=usd"
)


# ============================================================
# CONFIGURACIÓN DE LA ESTRATEGIA
# ============================================================

COMISION = 0.001


# ============================================================
# CACHE DE COINGECKO
# ============================================================

cache_coingecko = {}

INTERVALO_COINGECKO = 15


# ============================================================
# BINANCE
# ============================================================

def obtener_binance(symbol):
    """
    Obtiene Bid y Ask de Binance.
    """

    try:

        url = URL_BINANCE.format(symbol)

        request = Request(
            url,
            headers={"User-Agent": "Mozilla/5.0"}
        )

        with urlopen(request, timeout=10) as respuesta:

            datos = json.loads(
                respuesta.read().decode()
            )

        bid = float(datos["bidPrice"])
        ask = float(datos["askPrice"])

        return bid, ask

    except Exception as error:

        print("Error Binance:", error)

        return None, None


# ============================================================
# COINGECKO
# ============================================================

def obtener_coingecko(coin_id):
    """
    Obtiene el precio de CoinGecko.
    """

    ahora = time.time()

    if coin_id in cache_coingecko:

        datos_cache = cache_coingecko[coin_id]

        if ahora - datos_cache["hora"] < INTERVALO_COINGECKO:

            return datos_cache["precio"]

    try:

        url = URL_COINGECKO.format(coin_id)

        request = Request(
            url,
            headers={"User-Agent": "Mozilla/5.0"}
        )

        with urlopen(request, timeout=10) as respuesta:

            datos = json.loads(
                respuesta.read().decode()
            )

        precio = float(
            datos[coin_id]["usd"]
        )

        cache_coingecko[coin_id] = {
            "precio": precio,
            "hora": ahora
        }

        return precio

    except Exception as error:

        print("Error CoinGecko:", error)

        return None


# ============================================================
# SPREAD
# ============================================================

def calcular_spread(bid, ask):
    """
    Calcula el spread porcentual entre Bid y Ask.
    """

    if bid is None or ask is None:

        return None

    medio = (bid + ask) / 2

    if medio == 0:

        return None

    return ((ask - bid) / medio) * 100


# ============================================================
# CÁLCULO DE NIVELES
# ============================================================

def calcular_niveles(
    precio_actual,
    capital_total,
    capital_nivel,
    distancia,
    comision
):
    """
    Genera los niveles de compra y sus objetivos de venta.
    """

    niveles = []

    if precio_actual <= 0:
        return niveles

    if capital_total <= 0:
        return niveles

    if capital_nivel <= 0:
        return niveles

    if distancia <= 0:
        return niveles

    if comision < 0:
        return niveles

    cantidad_niveles = int(
        capital_total // capital_nivel
    )

    if cantidad_niveles < 1:
        return niveles

    for numero in range(1, cantidad_niveles + 1):

        precio_compra = precio_actual * (
            1 - distancia * (numero - 1)
        )

        if precio_compra <= 0:
            break

        objetivo = precio_compra * (
            (1 + comision) / (1 - comision)
        )

        inversion = capital_nivel

        ganancia_bruta = (
            objetivo - precio_compra
        ) / precio_compra

        ganancia_neta = (
            ganancia_bruta
            - (comision * 2)
        )

        ganancia_usdt = (
            inversion * ganancia_neta
        )

        niveles.append({

            "nivel": numero,

            "precio_compra": precio_compra,

            "objetivo": objetivo,

            "inversion": inversion,

            "ganancia_neta_porcentaje":
                ganancia_neta * 100,

            "ganancia_usdt":
                ganancia_usdt,

            "inversion_acumulada":
                inversion * numero
        })

    return niveles


# ============================================================
# RUTA PRINCIPAL
# ============================================================

@app.route("/")
def inicio():

    return render_template(
        "index.html",
        monedas=MONEDAS
    )


# ============================================================
# API DE PRECIOS
# ============================================================

@app.route("/api/precios/<moneda>")
def precios(moneda):

    moneda = moneda.upper()

    if moneda not in MONEDAS:

        return jsonify({
            "ok": False,
            "error": "Moneda no encontrada"
        }), 404

    datos = MONEDAS[moneda]

    bid, ask = obtener_binance(
        datos["binance"]
    )

    coingecko = obtener_coingecko(
        datos["coingecko"]
    )

    spread = calcular_spread(
        bid,
        ask
    )

    return jsonify({

        "ok": True,

        "moneda": moneda,

        "bid": bid,

        "ask": ask,

        "coingecko": coingecko,

        "spread": spread
    })


# ============================================================
# API DE CÁLCULO
# ============================================================

@app.route("/api/calcular", methods=["POST"])
def calcular():

    try:

        datos = request.get_json()

        moneda = datos.get("moneda", "BTC").upper()

        capital_total = float(
            datos.get("capital_total", 0)
        )

        capital_nivel = float(
            datos.get("capital_nivel", 0)
        )

        distancia_porcentaje = float(
            datos.get("distancia", 0)
        )

        comision_porcentaje = float(
            datos.get("comision", 0)
        )

        if moneda not in MONEDAS:

            return jsonify({
                "ok": False,
                "error": "Moneda no válida"
            }), 400

        if capital_total <= 0:

            return jsonify({
                "ok": False,
                "error": "El capital total debe ser mayor a 0"
            }), 400

        if capital_nivel <= 0:

            return jsonify({
                "ok": False,
                "error":
                    "El capital por nivel debe ser mayor a 0"
            }), 400

        if distancia_porcentaje <= 0:

            return jsonify({
                "ok": False,
                "error":
                    "La distancia debe ser mayor a 0"
            }), 400

        if comision_porcentaje < 0:

            return jsonify({
                "ok": False,
                "error":
                    "La comisión no puede ser negativa"
            }), 400

        # Convertimos porcentajes a decimal

        distancia = (
            distancia_porcentaje / 100
        )

        comision = (
            comision_porcentaje / 100
        )

        # ----------------------------------------------------
        # PRECIO ACTUAL
        # ----------------------------------------------------

        bid, ask = obtener_binance(
            MONEDAS[moneda]["binance"]
        )

        if ask is None:

            return jsonify({
                "ok": False,
                "error":
                    "No se pudo obtener el precio de Binance"
            }), 500

        # ----------------------------------------------------
        # NIVELES
        # ----------------------------------------------------

        niveles = calcular_niveles(

            precio_actual=ask,

            capital_total=capital_total,

            capital_nivel=capital_nivel,

            distancia=distancia,

            comision=comision
        )

        # ----------------------------------------------------
        # TOTALES
        # ----------------------------------------------------

        cantidad_niveles = len(niveles)

        inversion_total = sum(
            nivel["inversion"]
            for nivel in niveles
        )

        ganancia_total = sum(
            nivel["ganancia_usdt"]
            for nivel in niveles
        )

        capital_sobrante = (
            capital_total - inversion_total
        )

        return jsonify({

            "ok": True,

            "moneda": moneda,

            "precio_actual": ask,

            "bid": bid,

            "ask": ask,

            "cantidad_niveles":
                cantidad_niveles,

            "inversion_total":
                inversion_total,

            "capital_sobrante":
                capital_sobrante,

            "ganancia_total":
                ganancia_total,

            "niveles": niveles
        })

    except Exception as error:

        print("Error cálculo:", error)

        return jsonify({

            "ok": False,

            "error": str(error)

        }), 500


# ============================================================
# INICIAR SERVIDOR
# ============================================================

if __name__ == "__main__":

    print()
    print("==========================================")
    print("   CALCULADORA DE ORDENES - WEB")
    print("==========================================")
    print()
    print("Abrir en el navegador:")
    print("http://127.0.0.1:5000")
    print()

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=False
    )
