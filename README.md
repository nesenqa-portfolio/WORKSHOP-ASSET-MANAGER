# Workshop Asset Manager

[English version](README.en.md) · Español

Sistema local de gestión de activos y actividades para talleres de formación técnica. Este repositorio es una versión genérica de portafolio: conserva el flujo funcional del proyecto, sin identificar a la institución ni compartir inventarios, personas, documentación o registros de operación reales.

## Contexto y problemática

La idea de este proyecto surgió al analizar la dinámica de un taller destinado a la formación práctica, en el que diferentes instructores comparten un almacén de herramientas, máquinas y equipos. Si un equipo se deteriora, se devuelve en condiciones defectuosas o se utiliza durante una actividad distinta de la autorizada, resulta difícil reconstruir qué ocurrió cuando el control depende de apuntes manuales o no existe un registro consistente.

Con ello, busqué diseñar un sistema que permita conocer qué recursos están disponibles, cuáles se encuentran en uso, quién registró su retiro, para qué actividad y en qué condición los devolvió. También me interesaba diferenciar las tareas que un mismo instructor puede realizar dependiendo de la carrera o programa que enseña, sin limitar innecesariamente el acceso a herramientas comunes.

El objetivo es reducir errores y mejorar la trazabilidad, no atribuir automáticamente daños ni sustituir la inspección física. La responsabilidad debe evaluarse considerando las observaciones, el historial y el contexto.

## Funcionalidades

| Módulo | Implementación |
|---|---|
| Acceso | Cuentas de administrador e instructor; cambio de contraseña temporal, cierre de sesión y expiración por inactividad. |
| Inventario | Tipos de recursos y unidades identificadas por códigos internos únicos, ubicación, condición y estado. Consulta parcial de códigos o por nombre/modelo. |
| Planificación académica | Semestres con fechas de vigencia, programas/carreras, módulos, tareas y asignaciones de instructores a puestos. |
| Permisos | Selección de tareas autorizadas por carrera; acceso general a unidades por defecto y listas de exclusividad opcionales por instructor. |
| Actividades | Borradores, selección de recursos, reservas inmediatas con vencimiento, retiro, retiro adicional, devoluciones parciales y cierre o registro de pendientes. |
| Incidencias | Registrar discrepancias, daños o extravíos; bloquear la unidad para revisión; solicitar aclaración y decidir su resolución o mantenimiento. |
| Historial | Eventos de retiro y devolución, cambios de estado, correcciones anexas y conservación de códigos anteriores. |
| Reportes | Exportaciones Excel con seis hojas, CSV y visor de análisis opcional (Streamlit). Horas de custodia calculadas por unidad. |
| Persistencia | SQLite con transacciones, control de revisión, comprobantes de reintento y copias consistentes, con recuperación en carpeta separada. |

## Flujo de operación

1. El administrador configura el taller, crea periodos, puestos, programas/carreras, tareas, instructores y recursos.
2. El instructor accede a su cuenta y selecciona una actividad de un programa autorizado.
3. Selecciona los recursos y los códigos físicos de las unidades individuales; puede reservar o retirar.
4. Registra el retorno de cada unidad y su condición. Las unidades observadas quedan bloqueadas para revisión.
5. Cierra la actividad o declara trabajo pendiente. El administrador puede consultar incidencias, historial y reportes.

Los códigos pueden corresponder a las etiquetas físicas existentes; se ingresan y seleccionan en pantalla. La versión no incluye integración con lector de código de barras ni RFID. El sistema no programa reservas para fechas futuras ni calcula el avance curricular: registra las tareas habilitadas manualmente.

## Arquitectura

```text
Navegador local (HTML + CSS + JavaScript)
           |
       Flask / Waitress (API y sesiones)
           |
       operaciones.py (reglas de negocio y permisos)
           |
       SQLite (schema.sql, db.py)
            ├── Historial y estados
            ├── Copias/recuperación
            └── Excel / CSV -> visor Streamlit opcional
```

- `iniciar.py`: inicia el servicio local y selecciona modo de práctica u operación.
- `servidor.py`: API, sesiones y validación de peticiones.
- `operaciones.py`: reglas de disponibilidad, autorizaciones y transacciones.
- `db.py`, `schema.sql`: persistencia, esquema, configuración y copias.
- `demo.py`: genera exclusivamente datos ficticios en modo práctica.
- `static/`: interfaz del administrador e instructor, recursos visuales genéricos.
- `reportes.py`, `analisis.py`, `recuperar.py`: exportación, visor de reportes y recuperación.
- `tests/`: pruebas unitarias/de integración y ensayo funcional opcional de navegador.

## Ejecución local

Requisitos: Python 3.12, espacio para un entorno virtual y conexión a internet para la instalación inicial de dependencias. En Windows, abrir una terminal en la carpeta del repositorio:

```powershell
py -3.12 preparar.py --demo
```

El instalador crea `.venv`, instala las dependencias y abre el navegador. En Linux o macOS, usar Python 3.12:

```bash
python3.12 preparar.py --demo
```

El servidor de práctica corre en <http://127.0.0.1:8621>. Pulsar **Instructor A** o **Admin** en el inicio y luego **Ingresar**. Las credenciales precargadas son ficticias, generadas al iniciar el servicio y exclusivas de la práctica. Para volver a ejecutar, usar el intérprete de `.venv`:

```bash
python iniciar.py --demo
```

Para configurar una instalación vacía, sin datos de práctica, usar `python iniciar.py` y crear el administrador en el primer acceso (puerto 8620). Cambiar el puerto con `--puerto N`; usar `--sin-navegador` para no abrirlo automáticamente. La zona horaria es UTC por defecto, configurable mediante la variable `WORKSHOP_TIMEZONE` con una zona IANA.

Para el visor opcional, instalar `requirements-analisis.txt` dentro del entorno virtual y ejecutar `python -m streamlit run analisis.py` (puerto 8622). Seleccionar el Excel exportado por administración.

### Pruebas

Desde la raíz del repositorio y con las dependencias instaladas:

```bash
python -m unittest discover -s tests -p "test_*.py"
```

La prueba de navegador `python tests/navegador.py` requiere Playwright y Chromium; se ejecuta con una copia temporal y nunca con información del taller real.

Validación de esta edición: 22 pruebas unitarias/de integración superadas y arranque real del servidor verificado en modo práctica e instalación vacía mediante peticiones HTTP. Los archivos JavaScript superaron la comprobación sintáctica. El ensayo visual automatizado del navegador queda pendiente de verificar en un entorno con Chromium disponible.

## Alcance y privacidad

- Este proyecto se diseñó como una terminal local de uso compartido. No tiene integración institucional, acceso remoto ni autenticación centralizada. Utiliza una sola sesión activa por servicio.
- La base de práctica y la base de una instalación vacía se generan localmente y se mantienen separadas. No se incluye ninguna base, informe, contraseña de operación, logo institucional, inventario real ni historia de usuarios.
- Las contraseñas de operación se guardan mediante hash y la API comprueba autorización, revisión y cambios de cuenta. Las bases e informes no tienen cifrado propio; un despliegue requiere controlar accesos al sistema operativo, copias y almacenamiento.
- La aplicación conserva eventos y registros de custodia. No detecta uso físico omitido y no demuestra causalidad en incidentes por sí sola. No constituye un sistema de mantenimiento predictivo.
- Los iconos Lucide y la fuente Manrope se distribuyen con los avisos de licencia en `static/`.

La finalidad de esta versión es mostrar el diseño y desarrollo del flujo de trazabilidad en un contexto de ingeniería aplicada, no presentarla como producto certificado o desplegado institucionalmente.
