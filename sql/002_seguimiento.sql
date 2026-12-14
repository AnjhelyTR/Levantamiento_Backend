-- Extensión solicitada: resultados por intento y notificaciones dentro de Booki.
-- Ejecutar explícitamente en la base configurada. No modifica los registros previos.
CREATE TABLE IF NOT EXISTS resultado_cuestionario (
    id_resultado BIGINT AUTO_INCREMENT PRIMARY KEY,
    id_cuestionario INT NOT NULL,
    intento INT NOT NULL,
    aciertos INT NOT NULL,
    total INT NOT NULL,
    creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY resultado_intento_unico (id_cuestionario,intento),
    CONSTRAINT resultado_cuestionario_fk FOREIGN KEY (id_cuestionario) REFERENCES cuestionario(id_cuestionario),
    CONSTRAINT resultado_puntaje_valido CHECK(total > 0 AND aciertos >= 0 AND aciertos <= total AND intento > 0)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS notificacion_docente (
    id_notificacion BIGINT AUTO_INCREMENT PRIMARY KEY,
    id_docente INT NOT NULL,
    id_resultado BIGINT NOT NULL,
    leida_en DATETIME NULL,
    UNIQUE KEY notificacion_resultado_unico (id_resultado),
    INDEX notificacion_destinatario (id_docente,id_notificacion),
    CONSTRAINT notificacion_docente_fk FOREIGN KEY (id_docente) REFERENCES docente(id_docente),
    CONSTRAINT notificacion_resultado_fk FOREIGN KEY (id_resultado) REFERENCES resultado_cuestionario(id_resultado)
) ENGINE=InnoDB;
