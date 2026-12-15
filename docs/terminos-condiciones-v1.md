# Términos y Condiciones de MoveOut

**Versión candidata:** `2026-12-15`  
**Estado:** borrador para revisión del equipo y asesoría legal; no publicar ni habilitar en producción todavía.  
**Fecha propuesta:** 15 de diciembre de 2026

> Antes de publicar, completar los campos entre corchetes, confirmar que las políticas de privacidad y retención implementadas coincidan con el texto, y obtener la revisión correspondiente. Si cambia el texto después de aceptaciones, publicar una nueva versión inmutable.

## 1. Aceptación y alcance

MoveOut es una aplicación móvil de bienestar digital que ayuda a la persona usuaria a observar y regular el tiempo de uso de aplicaciones, configurar límites e intervenciones y realizar pausas breves de movimiento. Al crear una cuenta, la persona debe aceptar esta versión de los Términos y Condiciones. El sistema registra la versión aceptada y la fecha de aceptación.

La aceptación de estos términos no reemplaza el aviso de privacidad, no concede permisos del sistema operativo ni constituye consentimiento para tratamientos opcionales de datos. Cuando una función dependa de un permiso o consentimiento específico, MoveOut debe solicitarlo por separado y explicar su finalidad antes de activarla.

## 2. Elegibilidad y cuenta

La versión inicial y el piloto están destinados exclusivamente a personas de 18 años o más. Al registrarse, la persona declara que tiene al menos 18 años. MoveOut no habilita cuentas para menores de edad en esta versión.

La persona debe proporcionar un correo electrónico válido, mantener la confidencialidad de su contraseña y usar la recuperación de cuenta si pierde acceso. El registro y la recuperación requieren conexión con el backend. La persona puede cerrar sesión; cambiar la contraseña invalida las sesiones existentes.

**Responsable del servicio y contacto para solicitudes:** [nombre de la persona o entidad responsable] — [correo de contacto]. Completar antes de publicar.

## 3. Funciones y uso responsable

MoveOut permite configurar reglas por aplicación, límites diarios, niveles de intervención, contextos y preferencias de pausas. Según la configuración y las capacidades de Android, puede presentar notificaciones o superposiciones y mantener una limitación temporal mediante los mecanismos permitidos por el sistema operativo. Si Android no permite impedir el acceso a una aplicación, la intervención puede degradarse a una superposición.

La persona usuaria decide qué aplicaciones y límites configurar y puede administrar permisos de cámara y ubicación desde Android. Si se deniega o revoca un permiso, MoveOut limita las funciones que dependen de él y conserva las alternativas disponibles, como seleccionar un contexto manualmente o realizar una pausa sin cámara.

MoveOut puede mantener rachas, desafíos, trofeos y extensiones de tiempo adicionales bajo los límites configurados. Las extensiones son excepcionales, controladas y no ilimitadas.

## 4. Naturaleza del servicio

MoveOut es una herramienta de promoción de hábitos y bienestar digital. No es un servicio médico y no diagnostica, previene, trata ni sustituye la evaluación o indicación de profesionales de la salud. Las métricas, rachas, recomendaciones y resultados de verificación de ejercicios no son diagnósticos, prescripciones ni evaluaciones clínicas o biomecánicas.

La verificación compatible con cámara se procesa localmente en el dispositivo mediante MediaPipe. El video no se envía ni se almacena en el backend; se sincronizan solo resultados derivados necesarios para la pausa, como repeticiones, series, cumplimiento o no detección.

## 5. Información y tratamiento de datos

Para operar las funciones descritas, MoveOut puede tratar datos de cuenta y configuración, eventos de uso reportados por Android, intervenciones, resultados de pausas, métricas y progreso de gamificación. La ubicación solo se conserva asociada al contexto que la persona configure; MoveOut no mantiene un historial continuo de ubicaciones. Estos datos no se utilizan para asignar a la persona una condición médica o de salud.

Como máximos definidos para el proyecto, el SRS establece: datos de cuenta y configuración mientras la cuenta permanezca activa y hasta 30 días después de una solicitud de eliminación; eventos de uso, intervenciones y resultados de pausas por 180 días desde su registro; logs técnicos por 30 días; y ubicación asociada a un contexto solo mientras exista ese contexto. Una vez vencidos esos plazos, el análisis del piloto solo puede conservar datos anonimizados o agregados que no permitan identificar a la persona.

La información detallada sobre responsable, finalidades, destinatarios o encargados, transferencias, ejercicio de derechos y canales de contacto debe estar disponible en el aviso de privacidad independiente: [enlace al aviso de privacidad]. La aceptación de estos términos no amplía las finalidades declaradas allí.

## 6. Derechos, consultas y eliminación de cuenta

La persona puede presentar solicitudes de acceso, rectificación, supresión, oposición y portabilidad cuando sean aplicables, mediante [canal de privacidad]. También puede revocar los consentimientos opcionales desde Privacidad y permisos; la función dependiente debe desactivarse cuando sea técnicamente posible, sin bloquear las funciones restantes que no dependan de ella.

El procedimiento, los datos necesarios para verificar una solicitud y sus plazos de atención deben describirse en el aviso de privacidad. Completar el canal y el procedimiento antes de publicar esta versión.

## 7. Disponibilidad y funcionamiento sin conexión

Algunas funciones dependen de conexión, como crear o recuperar una cuenta y consultar información que existe únicamente en el backend. Cuando el dispositivo tenga la información necesaria, el monitoreo, la evaluación local de reglas, las intervenciones determinables localmente y las pausas pueden continuar sin conexión; los eventos pendientes se sincronizan al recuperar conectividad.

Las funciones del sistema operativo, permisos y conectividad pueden afectar la forma de presentar una intervención. MoveOut no debe describir como garantizada una limitación de acceso que Android no permita aplicar.

## 8. Cambios de estos términos

Cada texto publicado se identifica con una versión. Si se modifica el contenido, MoveOut publica una versión nueva y presenta el texto aplicable para su aceptación cuando corresponda. Las versiones aceptadas se conservan para mantener registro de qué texto aceptó cada cuenta.

## 9. Revisión previa a publicación

- Completar responsable legal, correo de contacto y canal de privacidad.
- Verificar los plazos de retención contra las políticas y procesos realmente desplegados.
- Identificar proveedores de infraestructura y correo, destinatarios, encargados y transferencias en el aviso de privacidad.
- Revisar el texto con el equipo responsable y asesoría legal antes de insertar la versión en `version_terminos` y establecer `CURRENT_TERMS_VERSION=2026-12-15`.

## Fuentes del proyecto

Este borrador se limita al alcance de la SRS rev. 2.1, especialmente RF-01, RF-02, RF-03, RF-07, RF-22, RF-23, RF-26, RNF-01, RNF-02, RNF-14, RNF-16 y OTR-01 a OTR-09. La SRS identifica como referencias la [Ley 19.628](https://www.bcn.cl/leychile/navegar?idNorma=141599) y la [Ley 21.719](https://www.bcn.cl/leychile/navegar?idNorma=1209272); esta última entra en vigencia el 1 de diciembre de 2026 según la Biblioteca del Congreso Nacional.
