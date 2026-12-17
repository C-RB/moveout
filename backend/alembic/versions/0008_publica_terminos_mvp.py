"""Publica la versión de términos vigente para el MVP."""
import sqlalchemy as sa
from alembic import op

revision = "0008"
down_revision = "0007"

VERSION = "2026-12-15"
TEXTO = """# Términos y Condiciones de MoveOut

## 1. Sobre MoveOut

MoveOut ayuda a observar y regular el uso de aplicaciones mediante límites, intervenciones, pausas activas y funciones de progreso. Es una herramienta de bienestar digital; no es un servicio médico ni diagnostica, trata o reemplaza la atención de profesionales de salud.

La persona usuaria puede configurar reglas, límites, contextos y nivel de intervención. El funcionamiento depende de los permisos y capacidades de Android. Si el sistema no permite bloquear una aplicación, MoveOut puede presentar una intervención alternativa. Sin cámara se puede usar la ruta manual de pausa; sin ubicación se puede seleccionar el contexto manualmente.

## 2. Edad y cuenta

La versión inicial y el piloto son para personas de 18 años o más. Al registrarse, la persona declara cumplir esta edad. No se habilitan cuentas para menores en esta versión.

El registro requiere un correo y una contraseña. La persona debe mantener su contraseña privada y usar la recuperación de cuenta si pierde acceso. El registro y la recuperación requieren conexión a internet.

Responsable y contacto: [nombre de persona o entidad] — [correo].

## 3. Permisos y datos

Aceptar estos términos no concede permisos de Android ni equivale a consentir tratamientos opcionales de datos. MoveOut debe explicar cada finalidad y pedir por separado los permisos o consentimientos necesarios. La persona puede revocar permisos desde Android y consentimientos opcionales desde Privacidad y permisos.

MoveOut puede tratar datos de cuenta y configuración, eventos de uso reportados por Android, intervenciones, resultados de pausas, métricas y progreso. La cámara se procesa localmente: el video no se envía ni se almacena en el backend. Solo se sincronizan resultados necesarios, como repeticiones, series o cumplimiento. La ubicación se guarda únicamente asociada a un contexto configurado; no se mantiene un historial continuo.

Según los plazos definidos por la SRS, los datos de cuenta y configuración se conservan mientras la cuenta esté activa y hasta 30 días después de una solicitud de eliminación; los eventos de uso, intervenciones y resultados de pausas, hasta 180 días; los logs técnicos, hasta 30 días; y la ubicación, mientras exista el contexto asociado. Después, para el análisis del piloto solo se conservan datos anonimizados o agregados.

La aceptación de términos no amplía las finalidades informadas en el aviso de privacidad: [enlace al aviso].

## 4. Derechos y consultas

La persona puede solicitar acceso, rectificación, supresión, oposición o portabilidad cuando corresponda, mediante [canal de privacidad].

## 5. Conexión y cambios de versión

Algunas funciones requieren conexión, como crear o recuperar una cuenta. Cuando el dispositivo tiene la información necesaria, puede continuar el monitoreo, la evaluación local de reglas y las pausas sin conexión; los eventos pendientes se sincronizan al recuperar internet.

Cada texto publicado tiene una versión. Si cambian estos términos, MoveOut publica una nueva versión y conserva el registro de las aceptaciones anteriores. No se modifica el texto de una versión ya aceptada.

La SRS cita la Ley 19.628 y la Ley 21.719."""


def upgrade() -> None:
    conexion = op.get_bind()
    texto_existente = conexion.execute(
        sa.text(
            "SELECT texto FROM version_terminos WHERE version_terminos = :version"
        ),
        {"version": VERSION},
    ).scalar_one_or_none()
    if texto_existente is not None and texto_existente != TEXTO:
        raise RuntimeError(
            f"La versión {VERSION} ya existe con un texto distinto; no se sobrescribirá."
        )
    if texto_existente is None:
        conexion.execute(
            sa.text(
                """INSERT INTO version_terminos (version_terminos, texto)
                   VALUES (:version, :texto)"""
            ),
            {"version": VERSION, "texto": TEXTO},
        )


def downgrade() -> None:
    raise NotImplementedError("Los términos aceptados no se eliminan; recrear la base de datos.")
