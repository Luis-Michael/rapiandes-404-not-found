from datetime import date
from typing import Literal
from pydantic import BaseModel, Field, ConfigDict, model_validator

class StrictModel(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)

class Punto(StrictModel):
    nombre: str = Field(min_length=2,max_length=200)
    lat: float = Field(ge=-90,le=90)
    lon: float = Field(ge=-180,le=180)

class Pedido(StrictModel):
    codigo: str = Field(pattern=r'^RA-[A-Za-z0-9-]{1,30}$')
    recogida: Punto
    entrega: Punto
    tipo: Literal['caliente','fria','helada']
    listo_min: float = Field(ge=0,le=240,description='Minutos desde hora_inicio hasta estar listo; 0 si ya está listo')

class Solicitud(StrictModel):
    origen: Punto
    pedidos: list[Pedido] = Field(min_length=1,max_length=5)
    vehiculo: Literal['moto','bicicleta']
    hora_inicio: str = Field(pattern=r'^(?:[01]\d|2[0-3]):[0-5]\d$')
    fecha: date
    compartimentos_separados: bool
    @model_validator(mode='after')
    def revisar(self):
        if len({p.codigo for p in self.pedidos})!=len(self.pedidos):
            raise ValueError('Códigos de pedido duplicados')
        tipos={p.tipo for p in self.pedidos}
        if {'caliente','helada'} <= tipos and not self.compartimentos_separados:
            raise ValueError('Confirma compartimentos separados para caliente y helado (Manual §4).')
        return self
