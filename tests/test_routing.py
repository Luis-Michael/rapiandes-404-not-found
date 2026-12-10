import itertools,random,math,json
import pytest
from rapiandes.routing import optimizar,viaje_min,LIMITES
from rapiandes.models import Solicitud
from rapiandes.geography import fichas,parroquia,matriz
from rapiandes.config import ROOT
from rapiandes.service import calcular,registrar

def brute(pedidos,m):
    # Oráculo independiente para 3 pedidos: todas las permutaciones sin poda.
    mejor=float('inf')
    for perm in itertools.permutations(range(1,len(m))):
        vistos=set();carga=set();t=0.;km=0.;last=0;inicio={};ok=True
        for node in perm:
            i=(node-1)//2;pick=node%2==1
            if (not pick and i not in carga) or (pick and len(carga)>=3):ok=False;break
            km+=m[last][node];t+=m[last][node]/22*60
            if pick:t=max(t,pedidos[i]['listo_min'])
            t+=3
            if pick:carga.add(i);inicio[i]=t
            else:
                if t-inicio[i]>LIMITES[pedidos[i]['tipo']]+1e-9:ok=False;break
                carga.remove(i)
            last=node;vistos.add(node)
        if ok:mejor=min(mejor,km)
    return mejor

@pytest.mark.parametrize('seed',range(8))
def test_exacto_contra_permutaciones(seed):
    r=random.Random(seed);m=[[0 if i==j else r.uniform(.1,2) for j in range(7)] for i in range(7)]
    ps=[{'codigo':f'RA-{i}','tipo':r.choice(list(LIMITES)),'listo_min':r.randrange(10)} for i in range(3)]
    out=optimizar(ps,m)
    esperado=brute(ps,m)
    assert out['factible']==math.isfinite(esperado)
    if out['factible']:assert out['resultado']['km']==pytest.approx(esperado)

def test_pico_cruce():
    assert viaje_min(1,0,'moto',1019)==pytest.approx(1+(1-22/60)/15*60)
    assert viaje_min(14,0,'bicicleta',1020)==60

def test_inviable():
    assert not optimizar([{'codigo':'RA-1','tipo':'helada','listo_min':0}],[[0,1,1],[1,0,10],[1,10,0]])['factible']

def test_preparacion_pago():
    r=optimizar([{'codigo':'RA-1','tipo':'caliente','listo_min':10}],[[0,1,1],[1,0,1],[1,1,0]])['resultado']
    assert r['pasos'][0]['fin_min']==13
    assert r['km']==2 and r['km_con_carga']==1
    assert r['pago_usd']==2.85

def test_cobertura_y_fichas():
    fs=fichas();assert len(fs)==120
    assert all('LATITUD:' not in f['texto'] and 'LONGITUD:' not in f['texto'] for f in fs)
    assert parroquia({'lat':-.2029,'lon':-78.491})=='Mariscal Sucre'
    assert parroquia({'lat':-.198,'lon':-78.436}) is None
    with pytest.raises(ValueError,match='Fuera de cobertura'):matriz([{'nombre':'Cumbayá','lat':-.198,'lon':-78.436}])

def test_escenario_y_registro(tmp_path):
    datos=json.loads((ROOT/'datos_adicionales/escenario_demo.json').read_text())
    result=calcular(datos);r=result['exacto']['resultado'];h=result['heuristica']['resultado']
    assert r and h and r['km']<=h['km']+1e-9
    assert len(r['pasos'])==10
    assert max(s['carga_despues'] for s in r['pasos'])<=3
    for i,p in enumerate(datos['pedidos']):
        recogida=next(s for s in r['pasos'] if s['parada']==f'R{i+1}')
        entrega=next(s for s in r['pasos'] if s['parada']==f'E{i+1}')
        assert entrega['fin_min']>recogida['fin_min']
        assert entrega['edad_entrega_min']<=LIMITES[p['tipo']]
    path=tmp_path/'registro.txt'
    assert not registrar(result,'Prueba','',True,path)['ok']
    assert not path.exists()
    assert not registrar(result,'Prueba','moto',False,path)['ok']
    assert registrar(result,'Prueba','moto',True,path)['ok']
    assert registrar(result,'Prueba','moto',True,path)['duplicado']
    assert len(path.read_text().splitlines())==1

def test_campos_invalidos():
    d=json.loads((ROOT/'datos_adicionales/escenario_demo.json').read_text())
    d['pedidos'][0].pop('entrega')
    with pytest.raises(ValueError):Solicitud.model_validate(d)

def test_componentes_separados():
    d=json.loads((ROOT/'datos_adicionales/escenario_demo.json').read_text());d['compartimentos_separados']=False
    with pytest.raises(ValueError):Solicitud.model_validate(d)

def test_variantes_direcciones_sin_red():
    from rapiandes.geography import buscar_direccion
    for q in ['Plaza Foch, Quito','Avenida 6 de Diciembre y Avenida Eloy Alfaro, Quito',
              'Av. Amazonas y Av. Colón, Edificio de oficinas, piso 4',
              'Av. Orellana y 12 de Octubre, Quito, Ecuador']:
        r=buscar_direccion(q)
        assert len(r['candidatos'])==1 and not r['requiere_confirmacion']
