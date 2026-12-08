# Catálogo de reglas de RevisaIA

Generado desde `config/reglas.toml` y `config/taxonomia.toml` con `python -m revisaia catalogo`. No lo edite a mano: cambie el catálogo y vuelva a generarlo.

Métodos: D compara campos estructurados; T busca términos en la observación; IA usa el modelo local. «T + IA» significa que, si los términos no resuelven el caso, decide la IA con el criterio indicado. Los términos no distinguen tildes ni mayúsculas, aceptan el plural y con «*» final aceptan cualquier terminación.

| Regla | Nombre | Versión | Método | Severidad | Campo | Tipo de error |
|---|---|---|---|---|---|---|
| R01 | Gestión negativa con apercibimiento o con entrega | 1 | T | advertencia | observacion | Código mal usado |
| R02 | Código D11 o D12 en materia penal | 1 | D | advertencia | codigo | Código mal usado |
| R03 | Observación incompleta | 1 | D | advertencia | observacion | Otros |
| R04 | Apercibimiento 26 faltante o improcedente | 1 | D | advertencia | apercibimientos | Código mal usado |
| R05 | Fecha escrita con «/» | 1 | T | advertencia | observacion | Fechas mal escritas |
| R06 | Tramitación positiva sin documento mencionado | 1 | T + IA | advertencia | observacion | Documentos |
| R07 | Fecha igual o posterior a la incorporación | 2 | D | advertencia | observacion | Fechas futuras |
| R08 | Fecha con 10 o más años de antigüedad | 1 | D | advertencia | observacion | Otros |
| R10 | Conserje sin confirmar domicilio o negativa de acceso | 1 | T + IA | advertencia | observacion | Quién informa o recibe |
| R11 | Búsqueda sin consignar SII ni mapas | 1 | T | advertencia | observacion | Otros |
| R13 | Familia D16 sin indicar quién confirma o informa | 1 | T + IA | advertencia | observacion | Quién informa o recibe, Supuestos legales |
| C02 | Fecha de certificación ausente o inválida | 1 | D | advertencia | fecha | Fechas mal escritas |
| C03 | Fecha inexistente en la observación | 1 | D | advertencia | observacion | Fechas mal escritas |
| C04 | Fecha posterior a la certificación (respaldo de R07) | 1 | D | advertencia | observacion | Fechas futuras |
| C05 | Fecha escrita sin separadores | 1 | T | advertencia | observacion | Fechas mal escritas |
| C06 | Entrega a una persona sin indicar quién recibe | 1 | T + IA | advertencia | observacion | Quién informa o recibe |
| C01 | Coherencia entre glosa y observación (IA) | — | IA | advertencia | observacion | Código mal usado |

## Definiciones comunes

- Tramitación positiva: códigos que comienzan con: «D», «E»
- Gestión negativa: códigos: «33», «298», «299», «141»
- Gestión negativa: códigos que comienzan con: «A», «B»
- Documentos que se reconocen en la observación: «resolución», «demanda», «liquidación», «acta», «oficio», «requerimiento», «querella», «sentencia», «citación», «escrito», «presentación», «denuncia», «mandamiento», «solicitud», «providencia», «decreto», «exhorto», «informe», «documento», «copia íntegra», «medida cautelar», «medida de protección»

## R01 · Gestión negativa con apercibimiento o con entrega

Versión 1 · método Texto · advertencia · campo observacion

- Frases que describen una entrega (se ignoran si van negadas): «entregué», «dejé», «dejando», «hice entrega», «se entrega», «se deja», «recibe», «recibió», «firma», «firmó»

Orientación al notificador: En una gestión negativa no marque apercibimientos ni describa entregas o documentos: indique por qué no se pudo notificar.

## R02 · Código D11 o D12 en materia penal

Versión 1 · método Determinística · advertencia · campo codigo

- Se aplica a los códigos: «D11», «D12»
- Se aplica a las competencias: «penal»

Orientación al notificador: Los códigos D11 y D12 no están vigentes en materia penal: use el código que corresponda al resultado de la diligencia.

## R03 · Observación incompleta

Versión 1 · método Determinística · advertencia · campo observacion

- No se aplica a los códigos: «F2», «F3», «F4», «F5»
- Palabras de tres o más letras exigidas: 1

Orientación al notificador: Describa en la observación cómo se realizó la diligencia: lugar, persona que atiende y resultado.

## R04 · Apercibimiento 26 faltante o improcedente

Versión 1 · método Determinística · advertencia · campo apercibimientos

- Se aplica a las competencias: «penal»
- Códigos que exigen el apercibimiento 26: «E1», «E2», «E3»
- Expresión que reconoce el apercibimiento 26: `(?<!\d)26(?!\d)`

Orientación al notificador: En materia penal, los códigos E1 a E3 llevan el apercibimiento del artículo 26; los demás códigos no lo llevan.

## R05 · Fecha escrita con «/»

Versión 1 · método Texto · advertencia · campo observacion

- Expresión que se busca: `(?<!\d)\d{1,2}/\d{1,2}(?:/\d{2,4})?(?!\d)`

Orientación al notificador: Escriba las fechas con guion y año completo, en formato DD-MM-AAAA (por ejemplo 29-05-2026).

## R06 · Tramitación positiva sin documento mencionado

Versión 1 · método Texto con respaldo de IA · advertencia · campo observacion

Criterio para la IA: La observación indica qué documento se notificó o entregó: una resolución, demanda, liquidación, acta u otro escrito o documento judicial, aunque lo nombre con otras palabras.

Orientación al notificador: Indique qué documento notificó (resolución, demanda, liquidación, acta u otro) y su fecha.

## R07 · Fecha igual o posterior a la incorporación

Versión 2 · método Determinística · advertencia · campo observacion

- Términos que anuncian un evento futuro (su fecha no se marca): «cita», «citan», «citad*», «audiencia», «comparecer», «comparecencia», «comparendo», «presentarse», «se presente»
- Caracteres máximos entre el término y la fecha: 30

Orientación al notificador: La fecha de un documento notificado no puede ser igual o posterior a su incorporación: revise que esté bien escrita.

## R08 · Fecha con 10 o más años de antigüedad

Versión 1 · método Determinística · advertencia · campo observacion

- Años de antigüedad: 10

Orientación al notificador: Revise la fecha citada: tiene diez años o más respecto de la incorporación y puede estar mal escrita.

## R10 · Conserje sin confirmar domicilio o negativa de acceso

Versión 1 · método Texto con respaldo de IA · advertencia · campo observacion

- Se aplica a los códigos: «D2», «D4», «D10», «D16»
- Términos que indican al conserje: «conserj*», «portero», «portera», «portería», «mayordomo»
- Términos de confirmación del domicilio (se ignoran si van negados): «confirm*», «ratific*», «reconoce», «reconoció», «vive en», «vive allí», «vive ahí», «reside en», «habita en», «domicilio correcto»
- Términos de negativa de acceso: «no se permite», «no permite», «no se permitió», «no permitió», «no se autoriza», «no autoriza», «no se autorizó», «no autorizó», «no deja», «no dejó», «se niega», «se negó», «niega el acceso», «negó el acceso», «acceso restringido», «ingreso restringido», «prohibido el ingreso», «prohíbe el ingreso», «sin acceso», «no es posible acceder», «no se puede acceder», «no fue posible acceder»

Criterio para la IA: Cuando la copia se deja con el conserje, la observación indica que el conserje confirmó que el notificado vive en el domicilio y que no se permitió el acceso al departamento u oficina.

Orientación al notificador: Si deja la copia con el conserje, indique que confirmó que la persona vive en el domicilio y que no se permitió el acceso.

## R11 · Búsqueda sin consignar SII ni mapas

Versión 1 · método Texto · advertencia · campo observacion

- Se aplica a los códigos: «A1», «A2», «A21»
- Términos que indican la consulta al SII: «SII», «Servicio de Impuestos Internos»
- Mapas reconocidos (cada término cuenta como un mapa): «cartografía», «Google Maps», «Google Earth», «Street View», «Mapcity», «Waze», «mapa»
- Mínimo de mapas distintos por código: A2: 2

Orientación al notificador: En una búsqueda sin resultado, consigne la verificación en el SII y en mapas (cartografía, Google Maps u otro). El código A2 exige dos mapas.

## R13 · Familia D16 sin indicar quién confirma o informa

Versión 1 · método Texto con respaldo de IA · advertencia · campo observacion

- Se aplica a las competencias: «familia»
- Se aplica a los códigos: «D16»
- Expresiones que indican quién informa (se ignoran si van negadas): «confirma», «confirmó», «confirman», «informa», «informó», «informan», «información entregada por», «vive en el lugar», «supuestos legales»

Criterio para la IA: En materia de familia con código D16, la observación indica quién confirmó o informó que el notificado vive en el lugar (supuestos legales).

Orientación al notificador: En familia con código D16, indique quién confirmó o informó que la persona vive en el lugar.

## C02 · Fecha de certificación ausente o inválida

Versión 1 · método Determinística · advertencia · campo fecha

Orientación al notificador: Registre la fecha de la gestión en formato DD-MM-AAAA.

## C03 · Fecha inexistente en la observación

Versión 1 · método Determinística · advertencia · campo observacion

Orientación al notificador: Revise la fecha citada en la observación: no existe en el calendario.

## C04 · Fecha posterior a la certificación (respaldo de R07)

Versión 1 · método Determinística · advertencia · campo observacion

Orientación al notificador: Revise las fechas posteriores a la gestión: si corresponden a una próxima visita o citación, indíquelo con claridad.

## C05 · Fecha escrita sin separadores

Versión 1 · método Texto · advertencia · campo observacion

- excluir_si_precede: «RUT», «RUN», «RIT», «RUC», «rol», «folio», «causa», «oficio», «N°», «Nº», «número», «teléfono», «fono», «celular», «cédula»
- ventana_exclusion: 15

Orientación al notificador: Escriba las fechas con guion, en formato DD-MM-AAAA (por ejemplo 16-01-2025 y no 16012025).

## C06 · Entrega a una persona sin indicar quién recibe

Versión 1 · método Texto con respaldo de IA · advertencia · campo observacion

- Se aplica a los códigos: (ninguno)
- glosa_entrega_a_persona: «persona adulta», «mayor de edad», «entregué copia a», «entregando copia a», «en poder de»
- identifica_persona: «madre», «padre», «hijo», «hija», «cónyuge», «esposo», «esposa», «pareja», «conviviente», «hermano», «hermana», «abuelo», «abuela», «tío», «tía», «sobrino», «sobrina», «nieto», «nieta», «suegro», «suegra», «cuñado», «cuñada», «yerno», «nuera», «familiar», «vecino», «vecina», «conserj*», «portero», «portera», «guardia», «nana», «empleada», «empleado», «trabajador», «trabajadora», «encargado», «encargada», «secretaria», «recepcionista», «dueño de casa», «dueña de casa», «arrendatario», «arrendataria», «de nombre», «quien dice ser», «quien dijo ser», «quien se identifica», «quien se identificó», «identificad*», «RUT», «cédula de identidad»

Criterio para la IA: Cuando la copia se entrega a una persona distinta del notificado, la observación indica quién la recibe. Basta cualquiera de estas formas: su nombre, su parentesco o relación con el notificado, o el rol que cumple en el lugar (dueño, empleado, encargado u otro).

Orientación al notificador: Si entrega la copia a otra persona, indique quién la recibe: su nombre, su relación con el notificado (madre, cónyuge, hijo) o su función (empleada, conserje).

## C01 · Coherencia entre glosa y observación (IA)

Método IA (etapa `ia`, pauta de coherencia en `revisaia/ia.py`). Compara el resultado descrito en la observación con el que declara la glosa: coherente, contradicción o ambiguo. No evalúa observaciones sin palabras.

Orientación al notificador: Revise que la observación respalde el resultado del código informado; si la diligencia fue fallida o parcial, use el código que corresponda.

## Pendientes

- R09 · Conserje con número de departamento: necesita la dirección, que la exportación no trae (P2).
- R12 · Laboral positiva (fojas, supuestos legales, lugar y dirección): necesita la dirección (P2).
- Tipos de error sin cobertura automática: Descripción del inmueble, Hora.
