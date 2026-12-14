"""Capa de servicios: reglas de negocio de Booki.

Los servicios orquestran a repositories/ (SQL puro) y validan los datos
antes de persistirlos. No conocen HTTP ni FastAPI.
"""