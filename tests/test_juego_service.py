"""Pruebas de los juegos (HUE10/11): cada partida cuesta `costo_copas`."""

import pytest

from services import juego_service as servicio
from services.excepciones import ConflictoDeNegocio
from tests.conftest import ConexionFalsa


def _preparar(monkeypatch, saldo, costo=8, existe=True):
    conexion = ConexionFalsa()
    monkeypatch.setattr(servicio.database, "get_connection", lambda: conexion)
    estado = {"saldo": saldo}
    monkeypatch.setattr(
        servicio.juego_repository,
        "obtener_activo",
        lambda id_juego, conexion=None: (
            {"id_juego": id_juego, "nombre": "Memoria", "costo_copas": costo} if existe else None
        ),
    )

    def _descontar(est, cantidad, conexion=None):
        if estado["saldo"] < cantidad:
            return False
        estado["saldo"] -= cantidad
        return True

    monkeypatch.setattr(servicio.estudiante_repository, "descontar_copas", _descontar)
    monkeypatch.setattr(
        servicio.estudiante_repository,
        "obtener_por_id",
        lambda est, conexion=None: {"cantidad_copas": estado["saldo"]},
    )
    partidas: list[tuple] = []
    monkeypatch.setattr(
        servicio.juego_repository,
        "registrar_partida",
        lambda est, juego, costo, conexion=None: partidas.append((est, juego, costo)),
    )
    monkeypatch.setattr(
        servicio.juego_repository,
        "obtener_progreso",
        lambda est, juego, conexion=None: {
            "veces_jugadas": len(partidas),
            "copas_gastadas": sum(p[2] for p in partidas),
            "fecha_ultima_partida": None,
        },
    )
    return partidas, conexion


def test_partida_con_saldo_descuenta_el_costo(monkeypatch):
    partidas, conexion = _preparar(monkeypatch, saldo=10)
    resultado = servicio.jugar(1, 2)
    assert resultado["costo_pagado"] == 8
    assert resultado["copas_restantes"] == 2
    assert resultado["veces_jugadas"] == 1
    assert resultado["copas_gastadas"] == 8
    assert partidas == [(1, 2, 8)]
    assert conexion.commiteada and not conexion.revocada


def test_saldo_exacto_alcanza(monkeypatch):
    partidas, _ = _preparar(monkeypatch, saldo=8)
    assert servicio.jugar(1, 2)["copas_restantes"] == 0
    assert len(partidas) == 1


def test_sin_saldo_suficiente_no_descuenta_ni_registra(monkeypatch):
    partidas, conexion = _preparar(monkeypatch, saldo=5)
    with pytest.raises(ConflictoDeNegocio, match="Te faltan 3 copas para jugar este juego"):
        servicio.jugar(1, 2)
    assert partidas == []
    assert conexion.revocada and not conexion.commiteada


def test_juego_inexistente_devuelve_none(monkeypatch):
    partidas, _ = _preparar(monkeypatch, saldo=50, existe=False)
    assert servicio.jugar(1, 99) is None
    assert partidas == []


def test_lista_indica_si_el_saldo_alcanza(monkeypatch):
    monkeypatch.setattr(
        servicio.estudiante_repository,
        "obtener_por_id",
        lambda est, conexion=None: {"cantidad_copas": 8},
    )
    monkeypatch.setattr(
        servicio.juego_repository,
        "listar_con_progreso",
        lambda est: [
            {"id_juego": 1, "costo_copas": 5},
            {"id_juego": 2, "costo_copas": 8},
            {"id_juego": 3, "costo_copas": 10},
        ],
    )
    assert [j["puede_jugar"] for j in servicio.listar(1)] == [True, True, False]
