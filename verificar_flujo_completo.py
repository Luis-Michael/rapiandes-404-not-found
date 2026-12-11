"""Ejecuta el escenario académico real cuando se autoriza el uso de Gemini."""
import argparse
from uuid import uuid4

from rapiandes.agents import datos_tool
from rapiandes.persistence import historial
from verificar_gemini import Verificacion, informar_error

ESCENARIO = '''
Planifica con las herramientas el escenario académico confirmado. Usa consultar_comanda
para RA-2041. Salgo de Plaza Foch en moto el 2026-12-15 a las 12:45. Confirmo compartimentos
separados. RA-2041 queda lista a las 12:52, así que listo_min=7.
RA-2042 Pizza Planet, caliente, listo_min=0, entrega Av. 6 de Diciembre y Av. Eloy Alfaro.
RA-2043 Crepes & Waffles, helada, listo_min=0, entrega Av. República de El Salvador y Portugal.
RA-2044 El Hornero, caliente, listo_min=0, entrega Av. Shyris y Naciones Unidas.
RA-2045 Los Ceviches De La 10, fria, listo_min=0, entrega Av. Orellana y Av. 12 de Octubre.
Resuelve restaurantes y direcciones con las herramientas y calcula la ruta. Aún no solicito el registro.
'''


def ejecutar(confirmar):
    prueba = Verificacion('flujo_completo')
    agente = prueba.asistente
    thread = uuid4().hex
    prueba.vision(thread)
    _, pasos = prueba.caso('imagen_a_mapa', ESCENARIO, thread)
    necesarias = {'consultar_comanda', 'buscar_restaurante', 'geocodificar_direccion', 'calcular_ruta'}
    assert necesarias <= {p['herramienta'] for p in pasos}, 'herramientas del escenario'
    ruta = agente.ultima
    assert ruta and ruta['exacto']['factible'] and ruta['heuristica']['factible'], 'factibilidad'
    exacto, heuristica = ruta['exacto']['resultado'], ruta['heuristica']['resultado']
    assert len(exacto['pasos']) == 10 and abs(exacto['km'] - 10.711) < .01, 'regresión de distancia y paradas'
    assert abs(heuristica['km'] - 20.579) < .01 and exacto['pago_usd'] == 12.69, 'comparación y pago'

    respuesta, pasos = prueba.caso(
        'registro_sin_vehiculo', 'Prepara el registro como Repartidor Demo sin confirmar el vehículo.', thread)
    assert 'vehículo' in respuesta.casefold(), 'petición de vehículo'
    assert not agente.contexto(thread).propuesta_registro, 'no aceptar registro sin vehículo'
    assert not any(datos_tool(p).get('ok') for p in pasos if p['herramienta'] == 'registrar_ruta'), 'registro inválido'
    _, pasos = prueba.caso('propuesta_de_registro', 'Solicito registrar la ruta como Repartidor Demo en moto.', thread)
    assert any(datos_tool(p).get('requiere_confirmacion') for p in pasos
               if p['herramienta'] == 'registrar_ruta'), 'propuesta de registro'
    if confirmar:
        archivo = prueba.carpeta / 'registro_demo.txt'
        respuesta = agente.confirmar_registro(thread, ruta['id'], 'Repartidor Demo', 'moto', True, archivo=archivo)
        assert respuesta['ok'], 'escritura del registro de demostración'
        assert any(fila['id'] == ruta['id'] for fila in historial(archivo)[0]), 'consulta del registro'
        prueba.casos.append({'caso': 'registro_confirmado', 'id': ruta['id']})
    else:
        print('La propuesta quedó pendiente de confirmación.')
    prueba.guardar()
    print('Informe local en', prueba.archivo)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--confirmar-registro-demo', action='store_true',
                        help='Autoriza guardar el registro ficticio en salidas/verificaciones.')
    opciones = parser.parse_args()
    try:
        ejecutar(opciones.confirmar_registro_demo)
    except Exception as error:
        informar_error(error)
        raise SystemExit(1) from None
