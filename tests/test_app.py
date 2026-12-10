from streamlit.testing.v1 import AppTest
from rapiandes.config import ROOT
def test_interfaz_sin_clave():
    at=AppTest.from_file(str(ROOT/'app.py'),default_timeout=30).run()
    assert not at.exception
    assert at.title[0].value=='RapiAndes'
    assert len(at.tabs)==3
    # Confirma los supuestos y ejecuta el motor, sin API ni respuestas simuladas.
    next(c for c in at.checkbox if c.label.startswith('Revisé')).check().run()
    next(b for b in at.button if b.label=='Calcular y comparar rutas').click().run()
    assert not at.exception
    assert len(at.metric)==3
    assert 'km' in at.metric[0].value
