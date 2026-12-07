
from flask import Flask, render_template, jsonify
import requests
from functools import lru_cache
from concurrent.futures import ThreadPoolExecutor, as_completed

app = Flask(__name__)

API = "https://pokeapi.co/api/v2"

# Sesión para realizar las consultas a PokeAPI
sesion = requests.Session()
sesion.headers.update({
    "User-Agent": "MiniPokedex"
})


@lru_cache(maxsize=5000)
def consultar_api(ruta):
    """Consulta la API y guarda las respuestas en caché."""

    if ruta.startswith("http"):
        url = ruta
    else:
        url = f"{API}/{ruta.strip('/')}/"

    respuesta = sesion.get(url, timeout=25)
    respuesta.raise_for_status()

    return respuesta.json()


def obtener_pokemon(nombre):
    return consultar_api(f"pokemon/{nombre}")


def obtener_especie(nombre):
    return consultar_api(f"pokemon-species/{nombre}")


def obtener_varios(nombres, funcion):
    """Consulta varios Pokémon al mismo tiempo."""

    resultados = []

    with ThreadPoolExecutor(max_workers=15) as ejecutor:

        tareas = [
            ejecutor.submit(funcion, nombre)
            for nombre in set(nombres)
        ]

        for tarea in as_completed(tareas):

            try:
                resultados.append(tarea.result())

            except requests.RequestException:
                continue

            except (KeyError, TypeError, ValueError):
                continue

    return resultados


def obtener_nombres_pokedex(region):
    datos = consultar_api(f"pokedex/{region}")

    return [
        entrada["pokemon_species"]["name"]
        for entrada in datos["pokemon_entries"]
    ]


def obtener_pokemon_tipo(tipo):
    datos = consultar_api(f"type/{tipo}")

    return [
        elemento["pokemon"]["name"]
        for elemento in datos["pokemon"]
    ]


def obtener_nombre_especie(datos_pokemon):
    return datos_pokemon["species"]["name"]


def obtener_cadena_evolutiva(cadena):
    nombres = [cadena["species"]["name"]]

    for evolucion in cadena.get("evolves_to", []):
        nombres.extend(obtener_cadena_evolutiva(evolucion))

    return nombres


def obtener_tipos(datos_pokemon):
    return [
        elemento["type"]["name"]
        for elemento in datos_pokemon["types"]
    ]


# pregunta 1

def responder_fuego_kanto():

    nombres = obtener_nombres_pokedex("kanto")
    datos = obtener_varios(nombres, obtener_pokemon)

    resultados = sorted({
        obtener_nombre_especie(pokemon)
        for pokemon in datos
        if "fire" in obtener_tipos(pokemon)
    })

    return {
        "title": "Pokémon de tipo fuego en Kanto",
        "answer": f"{len(resultados)} Pokémon",
        "detail": ", ".join(resultados) if resultados else "No se encontraron resultados."
    }


# pregunta 2

def responder_agua_altura():

    nombres = obtener_pokemon_tipo("water")
    datos = obtener_varios(nombres, obtener_pokemon)

    resultados = sorted({
        obtener_nombre_especie(pokemon)
        for pokemon in datos
        if pokemon.get("height") is not None
        and pokemon["height"] > 10
    })

    return {
        "title": "Pokémon de tipo agua con altura mayor a 10",
        "answer": f"{len(resultados)} Pokémon",
        "detail": ", ".join(resultados) if resultados else "No se encontraron resultados.",
        "note": "La altura de PokeAPI se expresa en decímetros. Mayor a 10 equivale a más de 1 metro."
    }


# pregunta 3

def responder_evolucion():

    # Pokémon inicial seleccionado: Bulbasaur
    especie = obtener_especie("bulbasaur")

    url_evolucion = especie["evolution_chain"]["url"]

    datos_evolucion = consultar_api(url_evolucion)

    nombres = obtener_cadena_evolutiva(
        datos_evolucion["chain"]
    )

    return {
        "title": "Cadena evolutiva de Bulbasaur",
        "answer": " → ".join(
            nombre.capitalize() for nombre in nombres
        ),
        "detail": "Bulbasaur es un Pokémon inicial de la región de Kanto."
    }


# pregunta 4

def responder_electricos():

    nombres = obtener_pokemon_tipo("electric")

    datos_pokemon = obtener_varios(
        nombres, obtener_pokemon
    )

    especies_unicas = sorted({
        obtener_nombre_especie(pokemon)
        for pokemon in datos_pokemon
    })

    datos_especies = obtener_varios(
        especies_unicas, obtener_especie
    )

    urls_evolucion = {}

    for especie in datos_especies:

        url = especie.get(
            "evolution_chain", {}
        ).get("url")

        if url:
            urls_evolucion[especie["name"]] = url

    resultados = []

    for nombre, url in urls_evolucion.items():

        try:
            cadena = consultar_api(url)

            especies = obtener_cadena_evolutiva(
                cadena["chain"]
            )

            if len(especies) == 1:
                resultados.append(nombre)

        except requests.RequestException:
            continue

    resultados.sort()

    return {
        "title": "Pokémon eléctricos sin evoluciones",
        "answer": f"{len(resultados)} Pokémon",
        "detail": ", ".join(resultados) if resultados else "No se encontraron resultados.",
        "note": "Se consideran especies cuya cadena evolutiva contiene una sola especie."
    }


# pregunta 5

def responder_ataque_johto():

    nombres = obtener_nombres_pokedex("original-johto")

    datos = obtener_varios(
        nombres, obtener_pokemon
    )

    if not datos:
        nombres = obtener_nombres_pokedex("johto")

        datos = obtener_varios(
            nombres, obtener_pokemon
        )

    mejor_pokemon = max(
        datos,
        key=lambda pokemon: next(
            (
                estadistica["base_stat"]
                for estadistica in pokemon["stats"]
                if estadistica["stat"]["name"] == "attack"
            ),
            0
        )
    )

    ataque = next(
        estadistica["base_stat"]
        for estadistica in mejor_pokemon["stats"]
        if estadistica["stat"]["name"] == "attack"
    )

    return {
        "title": "Mayor ataque base en Johto",
        "answer": mejor_pokemon["name"].capitalize(),
        "detail": f"Ataque base: {ataque}"
    }


# pregunta 6

def responder_velocidad():

    nombres = obtener_nombres_pokedex("national")

    datos_pokemon = obtener_varios(
        nombres, obtener_pokemon
    )

    nombres_especies = sorted({
        obtener_nombre_especie(pokemon)
        for pokemon in datos_pokemon
    })

    datos_especies = obtener_varios(
        nombres_especies, obtener_especie
    )

    legendarios = {
        especie["name"]
        for especie in datos_especies
        if especie.get("is_legendary")
    }

    candidatos = [
        pokemon
        for pokemon in datos_pokemon
        if obtener_nombre_especie(pokemon) not in legendarios
    ]

    if not candidatos:
        raise ValueError("No se encontraron Pokémon para comparar.")

    mejor_pokemon = max(
        candidatos,
        key=lambda pokemon: next(
            (
                estadistica["base_stat"]
                for estadistica in pokemon["stats"]
                if estadistica["stat"]["name"] == "speed"
            ),
            0
        )
    )

    velocidad = next(
        estadistica["base_stat"]
        for estadistica in mejor_pokemon["stats"]
        if estadistica["stat"]["name"] == "speed"
    )

    return {
        "title": "Pokémon no legendario con mayor velocidad",
        "answer": mejor_pokemon["name"].capitalize(),
        "detail": f"Velocidad base: {velocidad}"
    }


#pregunta 7

def responder_habitat():

    nombres = obtener_pokemon_tipo("grass")

    datos_pokemon = obtener_varios(
        nombres, obtener_pokemon
    )

    especies_unicas = sorted({
        obtener_nombre_especie(pokemon)
        for pokemon in datos_pokemon
    })

    datos_especies = obtener_varios(
        especies_unicas, obtener_especie
    )

    habitats = {}

    for especie in datos_especies:

        habitat = especie.get("habitat")

        if habitat and habitat.get("name"):

            nombre = habitat["name"]

            habitats[nombre] = habitats.get(nombre, 0) + 1

    if not habitats:
        return {
            "title": "Hábitat más común entre Pokémon de tipo planta",
            "answer": "No hay datos suficientes",
            "detail": "La API no devolvió hábitats para las especies consultadas."
        }

    mejor_habitat = max(
        habitats,
        key=habitats.get
    )

    return {
        "title": "Hábitat más común entre Pokémon de tipo planta",
        "answer": mejor_habitat.replace("-", " ").capitalize(),
        "detail": f"{habitats[mejor_habitat]} especies con este hábitat registrado."
    }


# pregunta8

def responder_menor_peso():

    # Se consulta el catálogo de Pokémon disponible.
    listado = consultar_api("pokemon?limit=2000")

    nombres = [
        elemento["name"]
        for elemento in listado["results"]
    ]

    datos = obtener_varios(
        nombres, obtener_pokemon
    )

    if not datos:
        raise ValueError("No se pudieron consultar los datos de peso.")

    peso_minimo = min(
        pokemon["weight"]
        for pokemon in datos
        if pokemon.get("weight") is not None
    )

    pokemon_ligeros = sorted({
        pokemon["name"]
        for pokemon in datos
        if pokemon.get("weight") == peso_minimo
    })

    return {
        "title": "Menor peso registrado en la API",
        "answer": ", ".join(
            nombre.capitalize()
            for nombre in pokemon_ligeros
        ),
        "detail": f"Peso: {peso_minimo / 10:g} kg",
        "note": "Se revisan los registros del catálogo Pokémon, incluidas las formas que devuelve el endpoint."
    }


# ruta

RESPUESTAS = {
    "fuego-kanto": responder_fuego_kanto,
    "agua-altura": responder_agua_altura,
    "evolucion": responder_evolucion,
    "electricos": responder_electricos,
    "ataque-johto": responder_ataque_johto,
    "velocidad": responder_velocidad,
    "habitat": responder_habitat,
    "peso": responder_menor_peso
}


@app.route("/")
def inicio():
    return render_template("index.html")


@app.route("/api/respuesta/<clave>")
def obtener_respuesta(clave):

    funcion = RESPUESTAS.get(clave)

    if funcion is None:
        return jsonify({
            "error": "Consulta no válida."
        }), 404

    try:
        return jsonify(funcion())

    except requests.RequestException:
        return jsonify({
            "error": "No se pudo conectar con PokeAPI. Intenta nuevamente en unos segundos."
        }), 503

    except (KeyError, IndexError, TypeError, ValueError) as error:
        return jsonify({
            "error": f"No fue posible procesar la respuesta: {error}"
        }), 500


# Ejecutar aplicación
if __name__ == "__main__":
    app.run(debug=True)
