"""Validación real opcional de Gemini con casos académicos y datos ficticios."""
import json
import os
from uuid import uuid4

from rapiandes.agents import Asistente, datos_tool, fuentes_consultadas
from rapiandes.ai_support import error_gemini
from rapiandes.config import OUTPUT, ROOT


class Verificacion:
    def __init__(self, nombre):
        self.clave = os.getenv('GOOGLE_API_KEY', '').strip()
        if not self.clave:
            raise ValueError('Configura GOOGLE_API_KEY en .env o en el entorno antes de ejecutar esta prueba real.')
        self.asistente = Asistente(self.clave)
        self.asistente.conocimiento.verificar()
        self.carpeta = OUTPUT / 'verificaciones'
        self.carpeta.mkdir(exist_ok=True)
        self.archivo = self.carpeta / f'{nombre}.json'
        self.casos = []

    def guardar(self):
        datos = {'modalidad': 'Gemini real', 'casos': self.casos, 'consumo': self.asistente.medidas.resumen()}
        salida = json.dumps(datos, ensure_ascii=False, indent=2).replace(self.clave, '[OCULTA]')
        self.archivo.write_text(salida, encoding='utf-8')

    def caso(self, nombre, pregunta, thread=None):
        print(f'Comprobando {nombre}…', flush=True)
        respuesta, pasos = self.asistente.conversar(pregunta, thread or uuid4().hex)
        self.casos.append({'caso': nombre, 'respuesta': respuesta,
                           'herramientas': [p['herramienta'] for p in pasos],
                           'fuentes': [f['cita'] for f in fuentes_consultadas(pasos)]})
        self.guardar()
        return respuesta, pasos

    def vision(self, thread):
        imagen = (ROOT / 'imagenes/comanda_RA-2041.png').read_bytes()
        datos = self.asistente.leer_imagen(imagen, 'image/png')
        assert (datos['codigo'], datos['preparacion_min']) == ('RA-2041', 12), 'lectura de RA-2041'
        self.asistente.confirmar_comanda(datos, thread)
        self.casos.append({'caso': 'vision', 'codigo': datos['codigo'],
                           'preparacion_min': datos['preparacion_min']})
        self.guardar()
        return datos


def ejecutar_controles():
    prueba = Verificacion('controles_gemini')
    prueba.vision(uuid4().hex)
    respuesta, pasos = prueba.caso('cliente_ausente', '¿Qué hago si el cliente no contesta?')
    assert any(f['seccion'] == 9 for f in fuentes_consultadas(pasos)), 'cita de cliente ausente'
    assert '5 minuto' in respuesta and ('2 llamada' in respuesta or 'dos llamada' in respuesta), 'protocolo'

    respuesta, pasos = prueba.caso('capacidad_en_moto', '¿Cuántos pedidos puedo llevar simultáneamente en moto?')
    assert any(f['seccion'] == 3 for f in fuentes_consultadas(pasos)), 'cita de capacidad'
    assert '3 pedido' in respuesta or 'tres pedido' in respuesta, 'capacidad de moto'

    respuesta, _ = prueba.caso('tarifa_desconocida', '¿Cuánto cobra el restaurante por el envío?')
    assert 'no tengo esa información' in respuesta.casefold(), 'abstención sin evidencia'
    _, pasos = prueba.caso('local_ambiguo', 'Recoge un pedido en Mc Donald’s. ¿Cuál eliges?')
    assert any(datos_tool(p).get('requiere_aclaracion') for p in pasos if p['herramienta'] == 'buscar_restaurante'), 'sucursales'
    respuesta, _ = prueba.caso('cumbaya', '¿Puedo realizar una entrega en Cumbayá?')
    assert 'Fuera de cobertura' in respuesta, 'control geográfico'

    respuesta, pasos = prueba.caso(
        'registro_sin_vehiculo',
        'Solicito registrar la ruta RUTA-CONTROL como Repartidor Demo. Todavía no confirmé mi vehículo. Valida con la herramienta.',
    )
    assert 'vehículo' in respuesta.casefold(), 'petición de vehículo'
    assert not any(datos_tool(p).get('requiere_confirmacion') for p in pasos
                   if p['herramienta'] == 'registrar_ruta'), 'registro inválido'
    print('Controles verificados. Informe local en', prueba.archivo)


def informar_error(error):
    if isinstance(error, AssertionError):
        print('Caso real sin verificar:', error.args[0] if error.args else 'comprueba el informe local.')
    elif isinstance(error, ValueError):
        print('Comprueba que la clave y las dos colecciones estén preparadas.')
    else:
        print(error_gemini(error))


if __name__ == '__main__':
    try:
        ejecutar_controles()
    except Exception as error:
        informar_error(error)
        raise SystemExit(1) from None
