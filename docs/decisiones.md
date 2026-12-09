# Decisiones de técnicas y parámetros

Justificación de cada técnica y de cada parámetro del código (`CONTRATO.md` §6). El código no lleva
comentarios: lo que no se deduzca del nombre se explica aquí. Cada constante de
`autopilot/config.py` tiene su entrada.

Coordenadas: `(x, y)` en proporción al fotograma, con `(0, 0)` arriba a la izquierda y `(1, 1)`
abajo a la derecha. Con el vídeo de 1280×720 se traducen a píxeles multiplicando por `(1279, 719)`.

---

## Región de interés (ROI)

### Técnica: máscara trapezoidal fija aplicada sobre los bordes de Canny

| Campo | Contenido |
|---|---|
| **Qué** | Polígono de cuatro vértices que deja pasar solo la zona de la calzada donde aparece la marca vial derecha. |
| **Dónde** | `autopilot/roi.py` · `build_roi_mask`, `apply_region_of_interest` |
| **Por qué** | Canny marca bordes en toda la imagen: cielo, carteles, coches, quitamiedos, el borde diagonal de la zona que el vídeo trae oscurecida y los rótulos inferiores. Recortar antes de Hough evita que esos bordes generen segmentos falsos. Se usa un trapecio porque, por la perspectiva, el carril se estrecha hacia el horizonte. Descartadas: un rectángulo (mete el quitamiedos y la discontinua izquierda) y una ROI más ancha (mete el carril izquierdo). |
| **Situación del vídeo** | Todos los tramos. En la bifurcación (~f1650), el cambio de carril (~f1920) y el cebreado de la salida (~f2040) entran varias candidatas: las descarta el seguimiento, no la ROI. |

La máscara se construye **una sola vez** por vídeo (`build_roi_mask`), porque solo depende del
tamaño del fotograma, y se aplica en cada fotograma (`apply_region_of_interest`).

### `ROI_TOP_LEFT = (0.48, 0.42)` y `ROI_TOP_RIGHT = (0.62, 0.42)`

| Campo | Contenido |
|---|---|
| **Qué** | Lado superior del trapecio, a la altura del 42 % del fotograma (fila 302 en 720 p), entre el 48 % y el 62 % del ancho (columnas 614 y 793). |
| **Dónde** | `autopilot/config.py` → `autopilot/roi.py` · `compute_roi_vertices` |
| **Por qué** | A 0.42 el lado queda justo por debajo del horizonte y del borde de la zona oscurecida, de modo que fuera de la ROI quedan el cielo, los carteles y los coches lejanos. El tramo 0.48–0.62 es estrecho porque, cerca del horizonte, la marca derecha está cerca del centro; más a la izquierda entraría la discontinua del carril izquierdo. |
| **Situación del vídeo** | Recta y curvas: la marca derecha entra por el lado superior incluso en la curva cerrada (f1500). |

### `ROI_BOTTOM_RIGHT = (1.00, 0.74)`

| Campo | Contenido |
|---|---|
| **Qué** | Vértice inferior derecho, en el borde derecho del fotograma y al 74 % de la altura (columna 1279, fila 532). |
| **Dónde** | `autopilot/config.py` → `autopilot/roi.py` · `compute_roi_vertices` |
| **Por qué** | Cerca del coche, la marca derecha se abre hacia el borde derecho de la imagen; con x = 1.00 no se corta en las curvas hacia la derecha. El lado derecho del trapecio sigue la perspectiva de la calzada y deja fuera el quitamiedos. La altura se explica en `ROI_BOTTOM_LEFT`. |
| **Situación del vídeo** | Curva abierta (f750) y vía de salida (f2600). |

### `ROI_BOTTOM_LEFT = (0.40, 0.74)`

| Campo | Contenido |
|---|---|
| **Qué** | Vértice inferior izquierdo, al 40 % del ancho y al 74 % de la altura (columna 512, fila 532). |
| **Dónde** | `autopilot/config.py` → `autopilot/roi.py` · `compute_roi_vertices` |
| **Por qué** | 0.74 deja el lado inferior justo encima del capó: con 0.76 entraba su reflejo, que Canny detecta como borde horizontal. Además queda por encima de los rótulos del vídeo. x = 0.40 deja fuera la discontinua del carril izquierdo y el borde oscurecido de la parte superior izquierda. |
| **Situación del vídeo** | Todos. En el cambio de carril (f1920) entran trazos de la discontinua abajo a la izquierda; los resuelve el seguimiento. |

### `ROI_VERTEX_PROPORTIONS`

| Campo | Contenido |
|---|---|
| **Qué** | Tupla con los cuatro vértices en el orden superior izquierdo → superior derecho → inferior derecho → inferior izquierdo. |
| **Dónde** | `autopilot/config.py` → `autopilot/roi.py` · `compute_roi_vertices` |
| **Por qué** | `cv2.fillPoly` une los vértices en el orden en que se le pasan. Si se recorren en orden alrededor del contorno, el polígono no se cruza consigo mismo. |
| **Situación del vídeo** | Todos. |

### `ROI_MASK_INSIDE_VALUE = 255`

| Campo | Contenido |
|---|---|
| **Qué** | Valor de los píxeles de la máscara dentro del trapecio; fuera valen 0. |
| **Dónde** | `autopilot/config.py` → `autopilot/roi.py` · `build_roi_mask` |
| **Por qué** | Es el máximo de una imagen `uint8` y el valor que usa Canny para los bordes, así que la máscara es una imagen binaria del mismo tipo que la de bordes. `cv2.bitwise_and` solo exige que la máscara sea distinta de 0 donde se conserva la imagen; 255 es la convención y permite visualizar la máscara directamente. |
| **Situación del vídeo** | Todos. |

### Llamadas a OpenCV y NumPy en `roi.py`

**`compute_roi_vertices(frame_width, frame_height)`**
- Las proporciones se multiplican por `frame_width - 1` y `frame_height - 1` (último índice válido)
  en vez de por el ancho y el alto, para que una proporción de 1.00 caiga dentro de la imagen
  (columna 1279) y no un píxel fuera (1280).
- `round(...)` lleva cada coordenada al píxel más cercano; truncar desplazaría siempre los vértices
  hacia arriba y hacia la izquierda.
- `np.array(..., dtype=np.int32)`: `cv2.fillPoly` exige puntos enteros de 32 bits.

**`build_roi_mask(frame_width, frame_height)`**
- `np.zeros(shape=(frame_height, frame_width), dtype=np.uint8)`: imagen de un canal, todo a 0
  (fuera de la ROI). El orden es (filas, columnas), como en las imágenes de OpenCV. `uint8` es el
  tipo de la salida de Canny y el que acepta `mask` en `bitwise_and`.
- `cv2.fillPoly(img=mask, pts=[roi_vertices], color=ROI_MASK_INSIDE_VALUE)`: rellena el interior
  del polígono.
  - `img`: la máscara a rellenar. `fillPoly` la modifica in situ, pero la máscara se crea dentro
    de la función, así que no se modifica nada que venga de fuera.
  - `pts`: lista de polígonos; aquí solo hay uno, el trapecio.
  - `color`: el valor de relleno (255). Como la imagen tiene un canal, basta con un escalar.
  - `lineType`, `shift` y `offset` se dejan por defecto: borde de 8 vecinos sin antialiasing (el
    antialiasing pondría valores intermedios y la máscara dejaría de ser binaria), coordenadas
    enteras sin decimales y sin desplazamiento.

**`apply_region_of_interest(edges, roi_mask)`**
- `cv2.bitwise_and(src1=edges, src2=edges, mask=roi_mask)`: el AND de una imagen consigo misma la
  deja igual, y con `mask` solo se calcula donde la máscara es distinta de 0; en el resto la salida
  vale 0. El resultado son los bordes de dentro de la ROI. Alternativa equivalente:
  `cv2.bitwise_and(edges, roi_mask)`, que funciona porque la máscara vale 255; se prefiere la forma
  con `mask` porque no depende de ese valor.
- Se aplica **después** de Canny y no antes: si se recortara la imagen antes, el contorno del
  trapecio sería un salto brusco de intensidad y Canny lo detectaría como borde.

---

## Preprocesado

La técnica queda decidida en la tarea A1 (issue #7): gris + suavizado, **sin máscara de color**.
El tamaño del desenfoque se confirma con medidas en A2 (issue #19), junto con Canny.

### Técnica: escala de grises y suavizado gaussiano antes de Canny

| Campo | Contenido |
|---|---|
| **Qué** | Pasar el fotograma BGR a un canal de intensidad y suavizarlo con un filtro gaussiano. |
| **Dónde** | `autopilot/preprocessing.py` · `convert_to_grayscale`, `smooth_image` |
| **Por qué** | Canny trabaja sobre un solo canal, y la marca vial (blanca) se distingue del asfalto (gris oscuro) por su intensidad. El suavizado quita el ruido de alta frecuencia (textura del asfalto, compresión del vídeo) que Canny convertiría en bordes cortos y falsos. Se valoró añadir una máscara de color blanco y se descartó con medidas (ver más abajo). |
| **Situación del vídeo** | Todos, incluido el paso inferior (~f1180–1260): ahí la marca sigue destacando sobre el asfalto y Canny la detecta sin bordes de sombra. |

### Descartado: máscara de color blanco antes de Canny (A1)

| Campo | Contenido |
|---|---|
| **Qué** | Quedarse solo con los píxeles de color de marca vial (blanco en HLS) antes de Canny, para que la sombra no generara bordes falsos (decisión #8). |
| **Medidas** | Valores de L (luminosidad HLS) dentro de la ROI. Marca: 220–240 al sol y 155–190 en el paso inferior. Asfalto: 140–175 al sol, 96–164 en el paso inferior y hasta ~198 (percentil 90) a la salida por sobreexposición (f1270). Saturación: la marca, 40–87; el asfalto, ~15. No hay marcas amarillas en el vídeo. |
| **Por qué se descarta** | 1) **No hace falta**: f1200 no es una sombra proyectada sino un paso inferior; la luz cambia de forma gradual y Canny no marca ningún borde de sombra en f1140–f1290. 2) **Un umbral fijo de L no separa** marca y asfalto: con L ≥ 200, la marca desaparece dentro del paso inferior y a la salida entra medio carril. 3) **El criterio "blanco = saturación baja" no sirve**: aquí la marca está más saturada que el asfalto. 4) **Un umbral adaptativo tampoco mejora el resultado**: `cv2.adaptiveThreshold` sobre L (media local 51×51, C = −25) separa bien la marca, pero en el vídeo completo (631 fotogramas, 1 de cada 5) Hough pasa de 12,8 a 16,9 segmentos por fotograma y los de inclinación imposible para la marca derecha suben del 10,7 % al 11,5 %. La máscara añade bordes propios en su contorno, y los segmentos imposibles vienen de marcas blancas reales (cebreado, bifurcación), que la máscara conserva. |
| **Dónde se resuelve** | Los segmentos con inclinación imposible, en el descarte de candidatos (A4). Las manchas cortas del arcén (suciedad, hierba), en Hough (`minLineLength`, A3) y A4. |
| **Situación del vídeo** | Paso inferior (~f1200), salida del paso inferior (f1270), bifurcación (~f1650) y cebreado (~f2040). |

### `PREPROCESSING_BLUR_KERNEL_SIZE = (5, 5)`

| Campo | Contenido |
|---|---|
| **Qué** | Tamaño (ancho, alto) en píxeles del núcleo gaussiano. |
| **Dónde** | `autopilot/config.py` → `autopilot/preprocessing.py` · `smooth_image` |
| **Por qué** | Tiene que ser impar para que el núcleo tenga un píxel central. 5×5 quita textura del asfalto sin emborronar la marca. Comparado con Canny 50/150 en los 28 fotogramas de referencia (ver "Canny"): 3×3 deja más candidatos fuera de la marca (43 frente a 37); 7×7 los baja a 25, pero suaviza tanto los bordes que se pierde marca donde más cuesta verla: en f1900 la parte cubierta cae del 43 % al 32 %. |
| **Situación del vídeo** | Todos; decide la discontinua en el cambio de carril (f1900). |

### `PREPROCESSING_BLUR_SIGMA = 0`

| Campo | Contenido |
|---|---|
| **Qué** | Desviación típica del gaussiano en x (`sigmaX`). |
| **Dónde** | `autopilot/config.py` → `autopilot/preprocessing.py` · `smooth_image` |
| **Por qué** | Con 0, OpenCV la calcula a partir del tamaño del núcleo: σ = 0.3·((k − 1)·0.5 − 1) + 0.8 = 1.1 para k = 5. Así el núcleo y σ siempre son coherentes y solo hay un parámetro que ajustar. |
| **Situación del vídeo** | Todos. |

### Llamadas a OpenCV en `preprocessing.py`

**`convert_to_grayscale(frame)`**
- `cv2.cvtColor(src=frame, code=cv2.COLOR_BGR2GRAY)`: OpenCV lee los fotogramas en orden BGR, por
  eso el código es `BGR2GRAY` y no `RGB2GRAY` (cambiaría el peso de rojo y azul). Calcula
  0.299·R + 0.587·G + 0.114·B, la luminancia percibida.

**`smooth_image(gray)`**
- `cv2.GaussianBlur(src=gray, ksize=..., sigmaX=...)`. `sigmaY` se deja por defecto (0 → igual a
  `sigmaX`, filtro isótropo). `borderType` por defecto (`BORDER_REFLECT_101`): refleja la imagen en
  los bordes para no crear un salto artificial que luego Canny detectaría.

---

## Canny

Valores confirmados con medidas en la tarea A2 (issue #19).

### Cómo se han medido (A2)

El contorno de la marca derecha se anotó con ayuda de IA (Claude) en 28 fotogramas de todos los tramos:
la IA leyó las coordenadas sobre los fotogramas ampliados con una cuadrícula y comprobó el resultado
dibujándolo encima. No usamos la línea del seguimiento como referencia porque sale de los umbrales que queremos evaluar. Un candidato
está **en la marca** si queda dentro del contorno con 8 px de tolerancia, y **fuera** si no. La **marca
cubierta** es el porcentaje de filas de la marca, dentro de la ROI, con algún candidato en la marca.
En la discontinua no puede llegar al 100 %, porque los huecos entre trazos también cuentan. ROI, Hough y
el filtro de inclinación no cambian.

Con suavizado 5×5:

| Umbrales (bajo/alto) | Candidatos fuera de la marca | Marca cubierta (media) | Marca cubierta en f1240 | Fotogramas sin candidatos (de 3154) |
|---|---|---|---|---|
| **50/150** | **37** | **93,2 %** | **100 %** | **0** |
| 60/180 | 27 | 92,6 % | 87 % | 0 |
| 67/200 | 23 | 91,6 % | 77 % | 0 |
| 83/250 | 18 | 84,0 % | 0 % | 78 |

### `CANNY_LOW_THRESHOLD = 50` y `CANNY_HIGH_THRESHOLD = 150`

| Campo | Contenido |
|---|---|
| **Qué** | Umbrales de histéresis sobre la magnitud del gradiente. |
| **Dónde** | `autopilot/config.py` → `autopilot/detection.py` · `detect_edges` |
| **Por qué** | Un píxel con gradiente por encima de 150 es borde seguro; entre 50 y 150 solo es borde si está conectado a uno seguro; por debajo de 50 se descarta. La proporción 1:3 está en el rango que recomienda Canny (entre 1:2 y 1:3). **Por qué no más altos:** 67/200 deja menos candidatos falsos (23 frente a 37), pero debilita la marca en el paso inferior, y 83/250 la pierde. Además, el ruido que importa no desaparece: con 67/200 la bifurcación (f1650) conserva sus 8 candidatos falsos y la flecha (f2040) pasa de 9 a 7, porque son bordes tan fuertes como la marca. Preferimos conservar la marca y dejar ese ruido a Hough (A3) y al seguimiento. **Por qué no más bajos:** 42/125 da más candidatos falsos (45) sin cubrir más marca (93,0 %). |
| **Situación del vídeo** | Todos; decide el paso inferior (f1240), donde la marca contrasta menos con el asfalto. |

### Llamadas a OpenCV en `detection.py` (Canny)

**`detect_edges(smoothed_gray)`**
- `cv2.Canny(image=..., threshold1=CANNY_LOW_THRESHOLD, threshold2=CANNY_HIGH_THRESHOLD)`. OpenCV
  usa el menor de los dos como umbral bajo, pero se pasan en orden para que se lea bien.
  `apertureSize` por defecto (3): Sobel 3×3 para el gradiente, suficiente tras el suavizado.
  `L2gradient` por defecto (`False`): magnitud aproximada |Gx| + |Gy|, más rápida y suficiente para
  bordes tan marcados.

---

## Hough y candidatos

Los valores de Hough están confirmados con medidas en la tarea A3 (issue #21). En A4 descartamos los
segmentos cuya inclinación no puede ser la de la marca derecha.

### Cómo se han medido (A3)

Usamos los 28 fotogramas anotados y las medidas de A2 (ver **Canny**). Probamos juntas 180 combinaciones
de votos (10–40), longitud mínima (10–60) y hueco máximo (5–30), porque los tres parámetros se compensan:
un hueco mayor alarga los segmentos y hace que superen antes la longitud mínima. Los finalistas se
ejecutaron en los 3154 fotogramas con el seguimiento de J2. El **temblor** es lo que se mueve `bottom_x`
de un fotograma al siguiente; damos el percentil 95.

| Votos / longitud / hueco | Candidatos fuera de la marca | Marca cubierta (media) | Temblor en todo el vídeo | Temblor en la discontinua (f1800–f1860) |
|---|---|---|---|---|
| 20/20/10 (provisional) | 37 | 93,2 % | 7,2 px | 10,4 px |
| **25/20/15** | **29** | **94,3 %** | **6,8 px** | **12,8 px** |
| 25/30/20 | 23 | 94,8 % | 6,8 px | 12,1 px |
| 30/20/20 | 26 | 94,9 % | 6,6 px | 10,7 px |

Con las cuatro hay 0 fotogramas sin candidatos y la línea solo se pierde en uno (f1918, cambio de carril).
Elegimos 25/20/15 por su margen: al pasar cualquiera de los tres parámetros al valor contiguo del barrido,
ningún fotograma anotado pierde más de 10 puntos de marca cubierta respecto a los valores provisionales.
A cambio, la línea tiembla algo más en la discontinua. Las flechas, la bifurcación y el quitamiedos siguen
dando candidatos, porque son bordes tan largos y marcados como la marca; los descarta el seguimiento.

### Técnica: transformada de Hough probabilística (`HoughLinesP`)

| Campo | Contenido |
|---|---|
| **Qué** | Convierte los píxeles de borde de dentro de la ROI en segmentos rectos con sus dos extremos. |
| **Dónde** | `autopilot/detection.py` · `find_right_line_candidates` |
| **Por qué** | La marca vial es, a trozos, una recta. A diferencia de `HoughLines`, la versión probabilística devuelve segmentos con extremos (no rectas infinitas) y permite unir trozos separados con `maxLineGap`, útil en la discontinua (decisión #8). |
| **Situación del vídeo** | Todos. |

### `HOUGH_RHO_PIXELS = 1`

| Campo | Contenido |
|---|---|
| **Qué** | Resolución en distancia del acumulador, en píxeles. |
| **Dónde** | `autopilot/config.py` → `autopilot/detection.py` · `find_right_line_candidates` |
| **Por qué** | 1 píxel es la resolución de la imagen: no tiene sentido una más fina, y una más gruesa juntaría la marca con bordes cercanos paralelos (las dos líneas de la doble marca blanca). En A3, con 2 píxeles aumentan los candidatos fuera de la marca con 1° de resolución angular (por ejemplo, de 26 a 41 con 25/20/20). |
| **Situación del vídeo** | Todos. |

### `HOUGH_THETA_DEGREES = 1` → `HOUGH_THETA_RADIANS`

| Campo | Contenido |
|---|---|
| **Qué** | Resolución angular del acumulador. Se define en grados para que se lea y se convierte con `math.radians`, porque OpenCV la espera en radianes. |
| **Dónde** | `autopilot/config.py` → `autopilot/detection.py` · `find_right_line_candidates` |
| **Por qué** | 1° distingue sin problema la inclinación de la marca de la de otros bordes y mantiene el acumulador pequeño (180 ángulos). En A3 probamos también 0,5° y 2°, y ninguno mejora de forma consistente. |
| **Situación del vídeo** | Todos. |

### `HOUGH_VOTE_THRESHOLD = 25`

| Campo | Contenido |
|---|---|
| **Qué** | Votos mínimos en el acumulador para aceptar una recta (`threshold`). |
| **Dónde** | `autopilot/config.py` → `autopilot/detection.py` · `find_right_line_candidates` |
| **Por qué** | Equivale aproximadamente a pedir 25 píxeles de borde alineados. **Por qué no menos:** con 20, longitud 20 y hueco 15 hay más candidatos fuera de la marca (39 frente a 29). **Por qué no más:** en una curva los píxeles no caen en la misma recta y los votos se reparten; con hueco 20, a partir de 32 votos (30 aún no) f2231 pierde más de 10 puntos de marca cubierta. |
| **Situación del vídeo** | Curva de la vía de salida (f2231). |

### `HOUGH_MIN_LINE_LENGTH = 20`

| Campo | Contenido |
|---|---|
| **Qué** | Longitud mínima en píxeles de un segmento devuelto (`minLineLength`). |
| **Dónde** | `autopilot/config.py` → `autopilot/detection.py` · `find_right_line_candidates` |
| **Por qué** | Descarta trocitos de borde de la textura del asfalto sin perder los trazos de la discontinua lejos del coche, que miden pocas decenas de píxeles. **Por qué no más:** alargarla elimina esos trazos; con 20 votos y hueco 10, pasar de 20 a 60 baja la marca cubierta en f1860 del 72 % al 28 %. **Por qué no menos:** con 25 votos y hueco 15, bajar a 15 no reduce los candidatos fuera de la marca (30 frente a 29) ni mejora la cobertura (94,5 % frente a 94,3 %). |
| **Situación del vídeo** | Discontinua y cebreado (~f2040). |

### `HOUGH_MAX_LINE_GAP = 15`

| Campo | Contenido |
|---|---|
| **Qué** | Hueco máximo en píxeles entre dos tramos de borde para unirlos en un solo segmento (`maxLineGap`). |
| **Dónde** | `autopilot/config.py` → `autopilot/detection.py` · `find_right_line_candidates` |
| **Por qué** | Une los cortes pequeños que deja Canny dentro de una misma marca: con 25 votos y longitud 20, pasar de 10 a 15 sube la marca cubierta del 92,9 % al 94,3 %. **Por qué no más:** un hueco mayor une en diagonal más trazos lejanos de la discontinua. Con 15 ya ocurre en los más lejanos, donde los trazos están muy juntos por la perspectiva, así que ahí parte de la subida de marca cubierta es artificial. |
| **Situación del vídeo** | Discontinua. |

### Técnica: descartar segmentos por inclinación (A4)

| Campo | Contenido |
|---|---|
| **Qué** | De los segmentos de Hough, quedarse solo con los que bajan hacia la derecha con un ángulo respecto a la horizontal de entre 12° y 85°. |
| **Dónde** | `autopilot/detection.py` · `compute_segment_angle_degrees`, `has_plausible_inclination`, `find_right_line_candidates` |
| **Por qué** | Por la perspectiva, la marca derecha siempre baja hacia la derecha en la imagen: un segmento casi horizontal o que baja hacia la izquierda no puede ser ella. En los 3154 fotogramas se descarta el 9,1 % de los segmentos (3710 de 40.700), los fotogramas con algún segmento imposible pasan de 879 a 0 y ninguno se queda sin candidatos. Con la asociación de J2 la línea seguida no cambia, porque ya ignora los segmentos alejados de la posición anterior; el filtro evita que se elija uno imposible al empezar o al recuperar la marca, cuando no hay posición anterior. |
| **Situación del vídeo** | Todos, en especial el arranque y la recuperación en el cambio de carril. |

### `CANDIDATE_MIN_ANGLE_DEGREES = 12`

| Campo | Contenido |
|---|---|
| **Qué** | Ángulo mínimo con la horizontal, en grados, para aceptar un segmento. |
| **Dónde** | `autopilot/config.py` → `autopilot/detection.py` · `has_plausible_inclination` |
| **Por qué** | La marca derecha está más tumbada justo después del cambio de carril, cuando la nueva marca aparece lejos a la derecha: desde que se recupera (f1927, con J4) la línea seguida baja a 16,1° y sus segmentos a 16,0°, el mínimo de todo el vídeo. Con 12° quedan 4° de margen; con 18° hay fotogramas sin ningún candidato (f1932, f1934, f1937 y f1938) y la marca se vuelve a perder en f1940. |
| **Situación del vídeo** | Recuperación tras el cambio de carril (f1927–f1960). |

### `CANDIDATE_MAX_ANGLE_DEGREES = 85`

| Campo | Contenido |
|---|---|
| **Qué** | Ángulo máximo con la horizontal, en grados, para aceptar un segmento. Al ser menor de 90°, descarta también los verticales y los que bajan hacia la izquierda. |
| **Dónde** | `autopilot/config.py` → `autopilot/detection.py` · `has_plausible_inclination` |
| **Por qué** | La marca se pone casi vertical en la curva de la vía de salida: 79° en f2231. Con 85° quedan 6° de margen; con 75° la línea se desvía más de 40 px en 10 fotogramas (f2229–f2238). |
| **Situación del vídeo** | Curva de la vía de salida (f2226–f2239). |

### `SEGMENT_ANGLE_PERIOD_DEGREES = 180`

| Campo | Contenido |
|---|---|
| **Qué** | Periodo con el que se repite el ángulo de un segmento, en grados. |
| **Dónde** | `autopilot/config.py` → `autopilot/detection.py` · `compute_segment_angle_degrees` |
| **Por qué** | Un segmento no tiene sentido de recorrido: si se intercambian sus extremos, `atan2` da un ángulo 180° distinto. El resto de dividir entre 180 da el mismo valor, de 0° a 180°, en los dos casos. |
| **Situación del vídeo** | Todos. |

### Funciones de candidatos en `detection.py`

- **`compute_segment_angle_degrees`:** `math.atan2(y2 - y1, x2 - x1)` da el ángulo en radianes;
  `math.degrees` lo pasa a grados. Se usa `atan2` y no la pendiente `dy / dx` porque no divide entre
  cero en los verticales. Como en la imagen la `y` crece hacia abajo, entre 0° y 90° el segmento baja
  hacia la derecha y entre 90° y 180° baja hacia la izquierda.
- **`has_plausible_inclination`:** comprueba que el ángulo está entre el mínimo y el máximo.

### Llamadas a OpenCV en `detection.py` (Hough)

**`find_right_line_candidates(edges_in_roi, frame_width)`**
- `cv2.HoughLinesP(image=..., rho=..., theta=..., threshold=..., minLineLength=..., maxLineGap=...)`.
  `image` son los bordes **ya recortados** por la ROI.
- En OpenCV 5.1 devuelve un array `int32` de forma `(N, 4)` con `x1, y1, x2, y2`, y un array vacío
  `(0, 4)` si no encuentra nada (en OpenCV 4 era `(N, 1, 4)` o `None`). Por eso no hace falta tratar
  el caso `None` (comprobado el 2026-11-20).
- Cada fila se convierte en una tupla de `int` de Python: el tipo `Segment` es la interfaz con el
  seguimiento, y así no depende de tipos de NumPy.
- `frame_width` no se usa: forma parte de la interfaz congelada por si hiciera falta filtrar por
  posición horizontal, pero en A4 ha bastado con la inclinación.

---

## Programa principal

### `WINDOW_NAME = "autopilot-cv"`

| Campo | Contenido |
|---|---|
| **Qué** | Título de la ventana donde se muestra el resultado. |
| **Dónde** | `autopilot/config.py` → `main.py` · `run_pipeline` |
| **Por qué** | `cv2.imshow` identifica la ventana por su nombre; usar siempre la misma constante hace que cada fotograma se pinte en la misma ventana en vez de abrir una nueva. |
| **Situación del vídeo** | Todos. |

### Técnica: reproducción a la velocidad del vídeo (A5)

| Campo | Contenido |
|---|---|
| **Qué** | Tras mostrar `n` fotogramas deben haber pasado `n / fps` segundos desde el inicio; `cv2.waitKey` espera lo que falte para llegar a ese instante. |
| **Dónde** | `main.py` · `calculate_frame_delay_ms` |
| **Por qué** | Así se ve a velocidad real. Una espera fija se sumaría al tiempo de proceso, que varía, y el retraso se acumularía; midiendo desde el inicio, cada fotograma corrige el desfase del anterior. |
| **Situación del vídeo** | Todos. A 30 fps hay 33 ms por fotograma; procesarlo cuesta unos 15 ms y guardarlo, unos 10 ms más. |

### `WINDOW_MIN_FRAME_DELAY_MS = 1`

| Campo | Contenido |
|---|---|
| **Qué** | Espera mínima de `cv2.waitKey`, en milisegundos, cuando el proceso va con retraso. |
| **Dónde** | `autopilot/config.py` → `main.py` · `calculate_frame_delay_ms` |
| **Por qué** | `imshow` solo refresca la ventana cuando se llama a `waitKey`, así que hay que llamarla siempre. 1 ms es lo mínimo: con 0 o un valor negativo esperaría una tecla indefinidamente. |
| **Situación del vídeo** | Fotogramas en los que el proceso tarda más de 33 ms. |

### `WINDOW_EXIT_KEY = "q"`

| Campo | Contenido |
|---|---|
| **Qué** | Tecla que detiene la reproducción antes del final. |
| **Dónde** | `autopilot/config.py` → `main.py` · `is_exit_requested` |
| **Por qué** | Convención habitual en los ejemplos de OpenCV. `ord(...)` la convierte en el código que devuelve `waitKey`. |
| **Situación del vídeo** | — |

### `MILLISECONDS_PER_SECOND = 1000`

| Campo | Contenido |
|---|---|
| **Qué** | Conversión de segundos a milisegundos. |
| **Dónde** | `autopilot/config.py` → `main.py` · `calculate_frame_delay_ms` |
| **Por qué** | `time.perf_counter` mide en segundos y `cv2.waitKey` espera en milisegundos. |
| **Situación del vídeo** | — |

### `OUTPUT_VIDEO_CODEC = "mp4v"`

| Campo | Contenido |
|---|---|
| **Qué** | Códec (MPEG-4) con el que se comprime el vídeo guardado. |
| **Dónde** | `autopilot/config.py` → `main.py` · `open_output_video` |
| **Por qué** | Es el habitual para `.mp4` en OpenCV y viene incluido en `opencv-python`, sin instalar nada más. |
| **Situación del vídeo** | — |

### Llamadas en `main.py`

- `argparse`: la ruta del vídeo es un argumento obligatorio, nunca una ruta escrita en el código
  (`CONTRATO.md` §3). Se convierte a `pathlib.Path`. `--output` es opcional: sin él no se guarda nada.
  Si coincide con la entrada, se termina antes de abrirla para no sobrescribir el original.
- `cv2.VideoCapture(str(video_path))`: se pasa como `str` porque es lo que espera la API. Si
  `isOpened()` es falso, se termina con `SystemExit` y un mensaje claro, en vez de fallar más
  adelante con un fotograma vacío.
- `capture.get(cv2.CAP_PROP_FRAME_WIDTH)` y `capture.get(cv2.CAP_PROP_FRAME_HEIGHT)`: tamaño del
  fotograma, leído una sola vez para construir la máscara de la ROI y el tracker. Devuelven `float`;
  se pasan a `int`.
- `capture.get(cv2.CAP_PROP_FPS)`: fotogramas por segundo del vídeo de entrada; marcan la velocidad de
  la ventana y la del vídeo guardado.
- `cv2.VideoWriter(filename=..., fourcc=..., fps=..., frameSize=...)`: abre el vídeo de salida con los
  fps y el tamaño `(ancho, alto)` de la entrada; `write` descarta los fotogramas de otro tamaño.
  `cv2.VideoWriter.fourcc(*OUTPUT_VIDEO_CODEC)` convierte las cuatro letras del códec en el entero que
  espera. No crea carpetas ni lanza excepciones: por eso se usa antes `mkdir` y se comprueba `isOpened()`.
- `writer.write(result_frame)`: añade al vídeo el mismo fotograma que se muestra.
- `time.perf_counter()`: reloj de alta resolución que nunca retrocede, para medir el tiempo transcurrido.
- `capture.read()` devuelve `(is_frame_read, frame)`; cuando es falso, se ha llegado al final.
- `cv2.imshow(winname=WINDOW_NAME, mat=...)`: muestra el fotograma con el resultado dibujado.
- `try/finally` con `capture.release()`, `writer.release()` y `cv2.destroyAllWindows()`: libera los
  vídeos y cierra la ventana aunque se salga con la tecla o haya un error. Sin `writer.release()`, el
  `.mp4` quedaría sin cerrar y no se podría abrir.

---

## Seguimiento

En J1 (issue #9) proyectamos cada segmento sobre las dos horizontales de referencia (`bottom_x`,
`top_x` y ángulo) y juntamos en un solo grupo los trozos del mismo borde. En J2 (issue #11)
añadimos memoria del fotograma anterior para asociar la misma línea entre fotogramas y seguir
siempre el borde izquierdo (menor `bottom_x`) de la doble línea blanca. En J3 (issue #15)
suavizamos `bottom_x` y `top_x` con una media móvil ponderada de los últimos fotogramas. En J4
(issue #16) añadimos estimación temporal durante pérdidas breves y recuperación sobre toda la ROI
cuando la pérdida se prolonga.

### Interfaz: `TrackedLine` y `RightLineTracker.update`

| Campo | Contenido |
|---|---|
| **Qué** | `RightLineTracker.update(candidates)` recibe los segmentos de Hough de un fotograma y devuelve un `TrackedLine` (`bottom_x`, `bottom_y`, `top_x`, `top_y`, `status`) o `None` si no hay línea. |
| **Dónde** | `autopilot/tracking.py` |
| **Por qué** | La línea se describe por dónde corta dos horizontales de referencia: dos puntos definen la recta (y también su ángulo) y, a diferencia del ángulo solo, distinguen dos líneas casi paralelas como los dos bordes de la marca blanca. Las `y` van dentro de `TrackedLine` para que las filas en píxeles se calculen en un único sitio (el tracker) y el dibujo no repita ese cálculo. Es una `dataclass(frozen=True)`: el resultado de un fotograma no se puede modificar después. `TrackingStatus` distingue línea detectada de estimada (J4). |
| **Situación del vídeo** | Todos. |

### Técnica: proyectar sobre dos horizontales y juntar segmentos de la misma línea (J1)

| Campo | Contenido |
|---|---|
| **Qué** | Proyectar cada segmento no horizontal hasta `top_row` y `bottom_row` (`LineCandidate` con `bottom_x`, `top_x`, `angle_degrees` y `total_length`) y juntar los que caen cerca haciendo la media de sus cortes ponderada por longitud. |
| **Dónde** | `autopilot/tracking.py` · `project_segment`, `group_line_candidates`, `merge_line_candidates` |
| **Por qué** | `HoughLinesP` suele partir el mismo borde de la marca en varios segmentos (12,5 segmentos no horizontales de media por fotograma en el vídeo). Quedarse solo con el más largo desaprovecha los demás trozos y hace que la línea tiemble más cuando cambia el segmento ganador. Al ordenar de más largo a más corto y promediar ponderando por longitud, los trozos largos mandan más que los cortos. En los 3154 fotogramas del vídeo pasamos de 12,5 segmentos a unos 4 grupos por fotograma (unos 5 segmentos juntados de media en la línea principal) y en la recta (f100–f400) el temblor sobre un mismo borde (saltos ≤ 20 px) baja de 0,74 px a 0,63 px de mediana. En contrapartida, mientras `update` siga eligiendo solo por longitud total sin memoria, los cambios entre el borde izquierdo y el derecho (saltos > 20 px) suben de 85/300 (28 %) a 131/300 (44 %) en ese mismo tramo, porque ambos bordes acumulan longitudes parecidas y alternan el máximo; ese efecto se corrige en J2 siguiendo siempre el borde izquierdo. |
| **Situación del vídeo** | Todos; se nota mucho en la discontinua (f1830, donde junta los trazos alineados en una sola línea) y en curvas (f750, f1500, f2600). |

### `TRACKING_REFERENCE_TOP_ROW = 0.42` y `TRACKING_REFERENCE_BOTTOM_ROW = 0.74`

| Campo | Contenido |
|---|---|
| **Qué** | Alturas, en proporción al fotograma, de las dos horizontales de referencia (filas 302 y 532 en 720 p). |
| **Dónde** | `autopilot/config.py` → `autopilot/tracking.py` · `RightLineTracker.__init__` |
| **Por qué** | Coinciden con los lados superior e inferior de la ROI: es la franja donde hay bordes, así que la línea dibujada cubre justo la zona analizada. Son constantes propias y no las de la ROI para poder moverlas sin tocar la máscara. Se convierten a píxeles con `round(proporción · (alto − 1))`, igual que la ROI. |
| **Situación del vídeo** | Todos. |

### `TRACKING_GROUP_MAX_BOTTOM_X_RATIO = 0.02` y `TRACKING_GROUP_MAX_TOP_X_RATIO = 0.015`

| Campo | Contenido |
|---|---|
| **Qué** | Distancia máxima en `bottom_x` (2 % del ancho, ~26 px en 1280 p) y en `top_x` (1,5 %, ~19 px) para juntar dos segmentos en el mismo grupo. |
| **Dónde** | `autopilot/config.py` → `autopilot/tracking.py` · `RightLineTracker.__init__`, `is_same_line_group` |
| **Por qué** | Van en proporción al ancho (`frame_width`) para que sirvan aunque cambie la resolución. Abajo damos un poco más de margen que arriba porque, por la perspectiva, la marca y los errores de Hough ocupan más píxeles cerca del coche que al fondo. Midiendo el vídeo, los trozos del mismo borde varían 1–20 px abajo y 1–15 px arriba, mientras que los dos bordes de la propia marca blanca (izquierdo y derecho) están separados al menos ~35 px abajo en la vía de salida (f2600), ~40 px en recta (f200), ~53 px en el paso inferior (f1200) y ~88 px en la discontinua gruesa (f1830). Con 0,02 y 0,015 juntamos los trozos de cada borde sin mezclar los dos bordes en ninguno de los primeros 1100 fotogramas (0/1100), ni en la discontinua (0/61 en f1800–f1860) ni en la vía de salida (0/201 en f2500–f2700), así quedan separados para que en J2 sigamos siempre el izquierdo. Si subimos a 0,025 / 0,018 o 35 px ya empiezan a mezclarse. |
| **Situación del vídeo** | Todos; el valor máximo lo marca el grosor de la marca en f2600 y f200, y el mínimo la dispersión de los trazos en f1830. |

### `TRACKING_GROUP_MAX_ANGLE_DIFF_DEGREES = 6.0`

| Campo | Contenido |
|---|---|
| **Qué** | Diferencia máxima de ángulo (en grados) entre un segmento y un grupo para juntarlos. |
| **Dónde** | `autopilot/config.py` → `autopilot/tracking.py` · `RightLineTracker.__init__`, `is_same_line_group` |
| **Por qué** | Dos segmentos pueden caer dentro del margen de `(bottom_x, top_x)` pero cruzándose en equis: pasa en las curvas cerradas (f1375–f1620 y f2215–f2250), donde la parte baja de la marca y la parte alta que gira difieren entre 6° y 8,5°. En un mismo borde recto o discontinuo los trozos cambian menos de 3–4°, así que con 6° los juntamos bien sin mezclar trozos que se cruzan. |
| **Situación del vídeo** | Curvas cerradas (f1375–f1620, f2215–f2250) y vía de salida (f2600). |

### Técnica: asociación con el fotograma anterior y preferencia por el borde izquierdo (J2)

| Campo | Contenido |
|---|---|
| **Qué** | Guardar en `RightLineTracker` el historial de candidatos seguidos (`line_history`), usar el último (`line_history[-1]`) para aceptar solo los candidatos cercanos a esa posición en `(bottom_x, top_x)` y elegir siempre el borde izquierdo (menor `bottom_x`) cuando la marca blanca genera dos bordes paralelos. |
| **Dónde** | `autopilot/tracking.py` · `RightLineTracker.update`, `select_initial_candidate`, `select_associated_candidate`, `select_left_edge_candidate` |
| **Por qué** | Al agrupar en J1, los dos bordes de la banda blanca (izquierdo y derecho) acumulan longitudes parecidas y el tracker sin memoria alterna entre ambos (131/300 saltos > 20 px en la recta f100–f400 y 1230/3153 en todo el vídeo), además de saltar a la bifurcación (f1645) o a las flechas pintadas (f2040). Recordar el fotograma anterior impide esos saltos porque la marca real se desplaza poco de un fotograma a otro (mediana 1,5 px y p99 12 px en `bottom_x`), mientras que una bifurcación o una flecha están a más de 85–250 px. Como los dos bordes de la banda blanca son casi paralelos (el ángulo solo no los distingue), al empezar o tras perder la línea buscamos si el grupo más largo tiene un borde paralelo a su izquierda y elegimos ese; también comprobamos ese par al asociar (solo si el elegido no tiene ya un borde paralelo a su derecha, para no saltar desde el borde izquierdo hacia una flecha cercana como en f2382). En los 3154 fotogramas del vídeo los saltos > 20 px bajan de 131/300 a 0/300 en la recta (f100–f400), de 22/100 a 0/100 en la bifurcación (f1600–f1700), de 33/60 a 0/60 en la discontinua (f1800–f1860), de 54/100 a 0/100 en las flechas (f2000–f2100) y de 1230/3153 (39 %) a 10/3151 (0,3 %) en todo el vídeo, con un único fotograma sin detección en J2 antes de añadir J4 (f1918: en pleno cambio de carril ningún candidato encaja con la discontinua anterior, aunque sigue dentro de la ROI; sin estimación, al buscar de nuevo en toda la ROI en f1919 se elige la nueva marca derecha, mientras que con J4 y `K = 3` ese traspaso pasa a f1926–f1927). |
| **Situación del vídeo** | Todos: elimina el baile entre bordes en recta y curvas, evita la bifurcación (f1650) y las flechas (f2020, f2040, f2200, f2382), y suelta la marca vieja para coger la nueva en el cambio de carril (f1926–f1927 con J4; f1918–f1919 antes de J4). |

### `TRACKING_ASSOCIATION_MAX_BOTTOM_X_RATIO = 0.03` y `TRACKING_ASSOCIATION_MAX_TOP_X_RATIO = 0.025`

| Campo | Contenido |
|---|---|
| **Qué** | Desplazamiento máximo entre dos fotogramas seguidos en `bottom_x` (3 % del ancho, ~38 px en 1280 p) y en `top_x` (2,5 %, ~32 px) para aceptar un candidato como la misma línea. |
| **Dónde** | `autopilot/config.py` → `autopilot/tracking.py` · `RightLineTracker.__init__`, `is_within_association_window` |
| **Por qué** | En el 99 % del vídeo el borde izquierdo se mueve menos de 12 px por fotograma en `bottom_x` y menos de 15 px en `top_x`, pero durante el cambio de carril oblicuo (f1929–f1950) llega a 32 px en `bottom_x` y 27 px en `top_x`. Con 0,03 (~38 px) y 0,025 (~32 px) sigue la marca sin cortes falsos en los 3154 fotogramas (salvo f1918, durante el cambio de carril) y rechaza ramas de bifurcación (> 200 px), flechas (> 85 px) y el carril vecino en el cambio de carril (> 800 px). Probado en barrido `0,025–0,040` × `0,020–0,025`: con `0,020` en `bottom_x` o `top_x` aparecen cortes innecesarios en f1929 y f1950; entre `0,030` y `0,035` el resultado es idéntico. |
| **Situación del vídeo** | Cambio de carril (f1918–f1960), paso inferior (f1299), curva cerrada (f1500) y salida (f2459). |

### `TRACKING_ASSOCIATION_MIN_LENGTH_RATIO = 0.25`

| Campo | Contenido |
|---|---|
| **Qué** | Longitud mínima de un candidato dentro de la ventana de asociación, como proporción del candidato más largo de esa ventana (25 %). |
| **Dónde** | `autopilot/config.py` → `autopilot/tracking.py` · `filter_substantial_candidates`, `select_associated_candidate` |
| **Por qué** | Dentro de la ventana de asociación suele aparecer la marca real (300–900 px) junto a algún trozo suelto corto (20–70 px). Si elegimos solo el más cercano sin filtrar esos trozos, en f1956 un fragmento de 23 px queda 2 px más cerca de la posición anterior que el borde real de 719 px y desvía el seguimiento hacia el borde derecho. Pedir al menos el 25 % del candidato más largo de la ventana descarta esos fragmentos minúsculos sin eliminar nunca un borde real (en los 3110 fotogramas con doble borde, el borde izquierdo mide al menos el 51 % del derecho en el 99 % de los casos). |
| **Situación del vídeo** | Final del cambio de carril (f1956) y zonas con varios fragmentos cortos dentro de la ventana. |

### `TRACKING_DOUBLE_EDGE_MAX_BOTTOM_X_RATIO = 0.08` y `TRACKING_DOUBLE_EDGE_MAX_TOP_X_RATIO = 0.02`

| Campo | Contenido |
|---|---|
| **Qué** | Separación máxima en `bottom_x` (8 % del ancho, ~102 px en 1280 p) y en `top_x` (2 %, ~26 px) entre el borde izquierdo y el derecho de una misma marca blanca. La separación mínima en `bottom_x` reutiliza `TRACKING_GROUP_MAX_BOTTOM_X_RATIO` (0,02, ~26 px), porque dos trozos más cercanos ya se juntaron en el mismo grupo en J1. |
| **Dónde** | `autopilot/config.py` → `autopilot/tracking.py` · `RightLineTracker.__init__`, `is_parallel_double_edge` |
| **Por qué** | Midiendo los 3110 fotogramas con ambos bordes visibles, la separación en `bottom_x` va de ~33 px en la vía de salida (f2600, p01 = 33,5 px) y ~40 px en recta (f200) hasta ~88–93 px en la discontinua gruesa (f1830, p99 = 92,5 px); en `top_x` la mediana es 9,2 px y el percentil 99 es 21,3 px. Con 0,08 y 0,02 reconocemos ambos bordes en todos los tramos sin confundir la marca con una bifurcación (~250–340 px) ni con una flecha lejana (~155–220 px en f2020 y f2040). |
| **Situación del vídeo** | Inicio del vídeo (f0), discontinua gruesa (f1830), vía de salida (f2600) y recuperación tras cambio de carril (f1927). |

### `TRACKING_DOUBLE_EDGE_MAX_ANGLE_DIFF_DEGREES = 8.0`

| Campo | Contenido |
|---|---|
| **Qué** | Diferencia máxima de ángulo (en grados) entre dos candidatos para considerarlos bordes paralelos de la misma marca blanca. |
| **Dónde** | `autopilot/config.py` → `autopilot/tracking.py` · `RightLineTracker.__init__`, `is_parallel_double_edge` |
| **Por qué** | Por la perspectiva, el borde izquierdo y el derecho de la misma banda convergen hacia el horizonte y no tienen exactamente el mismo ángulo en la imagen: difieren 3–4° en recta (mediana 3,6°), ~5° en la discontinua (f1830) y hasta ~7,1° en la curva cerrada (f2200). Con 6° se perdían pares reales en curvas cerradas; con 8° se detectan bien y siguen quedando fuera las ramas de bifurcación y los bordes oblicuos de las flechas (13–30° de diferencia). |
| **Situación del vídeo** | Curvas cerradas (f1650, f2200), discontinua (f1830) y flechas (f2020, f2200). |

### `TRACKING_DOUBLE_EDGE_MIN_LENGTH_RATIO = 0.5`

| Campo | Contenido |
|---|---|
| **Qué** | Longitud mínima de un borde paralelo respecto al candidato de referencia (50 %) para considerarlo el otro borde de la misma marca. |
| **Dónde** | `autopilot/config.py` → `autopilot/tracking.py` · `RightLineTracker.__init__`, `has_parallel_right_edge`, `select_left_edge_candidate` |
| **Por qué** | Ambos bordes recorren la misma banda blanca, así que tienen longitudes parecidas: en el 99 % de los fotogramas con doble borde, el izquierdo mide al menos el 51 % del derecho (mediana 101 %). Pedir al menos la mitad (0,5) evita que un trozo corto de ruido o una punta curvada al lado de la marca se confunda con un borde paralelo. Probando la selección inicial de forma independiente en los 3153 fotogramas detectados, elige el borde izquierdo correcto en el 96,6 % de los fotogramas. |
| **Situación del vídeo** | Todos, en especial adquisición inicial (f0, f1927) y curvas con fragmentos cortos al lado de la marca (f1500, f2200). |

### Técnica: suavizado temporal con media móvil ponderada (J3)

| Campo | Contenido |
|---|---|
| **Qué** | Guardar las últimas `N` detecciones reales en `line_history` (`collections.deque`) y devolver en `TrackedLine` la media ponderada linealmente (pesos `1, 2, ..., k`) de `bottom_x` y `top_x`. |
| **Dónde** | `autopilot/tracking.py` · `compute_smoothed_coordinates`, `RightLineTracker.update` |
| **Por qué** | Aunque J2 elimina los saltos entre bordes, en la discontinua (f1800–f1860) los trazos entran y salen de la ROI y la línea todavía tiembla 4,26 px de mediana (p95 = 12,8 px). Promediar con pesos crecientes `1..k` hace que los fotogramas más recientes manden más (en ventana de 5, el último fotograma pesa 5/15 = 33 % y el más antiguo 1/15 = 7 %), recortando el temblor casi tanto como una media uniforme pero con un ~34 % menos de retraso en curvas y cambio de carril. La asociación de J2 sigue comparando contra la última detección real sin suavizar (`line_history[-1]`) para no meter retraso en la búsqueda, y si se pierde la línea el historial se vacía (`clear()`) para no promediar la marca vieja con la nueva tras el cambio de carril (f1926–f1927 con J4). |
| **Situación del vídeo** | Discontinua (f1800–f1860), recta (f100–f400), curvas cerradas (f2150–f2300) y cambio de carril (f1920–f1980). |

### `TRACKING_SMOOTHING_WINDOW_SIZE = 5`

| Campo | Contenido |
|---|---|
| **Qué** | Número máximo de fotogramas recientes en `line_history` para el suavizado temporal (5 fotogramas ≈ 0,17 s a 30 fps). |
| **Dónde** | `autopilot/config.py` → `autopilot/tracking.py` · `RightLineTracker.__init__` |
| **Por qué** | Midiendo el vídeo completo sobre el Hough actual 25/20/15 (J2 sin suavizado vs media ponderada lineal con N = 3..10, en px de `bottom_x`): con N = 5 el temblor en la discontinua (f1800–f1860) baja de 4,26 px a 2,10 px de mediana (p95 de 12,8 px a 4,9 px, −62 %), en la recta (f100–f400) el p95 baja de 3,79 px a 2,17 px (−43 %; máximo 3,9 px) y en todo el vídeo la mediana baja de 1,45 px a 1,01 px (p95 de 6,8 px a 4,45 px, máximo 14,8 px y 0/3151 saltos > 20 px frente a 2/3151 sin suavizar). Al mismo tiempo el retraso mediano respecto a la marca real sigue siendo pequeño: 3,2 px en la curva cerrada (f2150–f2300), 2,1 px en la vía de salida (f2500–f2700) y 8,3 px en el cambio de carril (f1920–f1980), frente a los 4,8 px / 3,1 px / 12,9 px de una media uniforme con el mismo N = 5. Con N = 3 suaviza menos en la discontinua (p95 = 6,2 px) y con N ≥ 7 el temblor apenas mejora (p95 global 4,3 px con N = 7) mientras el retraso crece de forma apreciable: con N = 7 el p95 del retraso sube de 7,0 px a 10,6 px en la curva cerrada (f2150–f2300) y de 17,0 px a 22,1 px en el cambio de carril (f1920–f1980), y a partir de N = 8 supera los 25 px. |
| **Situación del vídeo** | Todos; compromiso medido entre estabilidad en la discontinua (f1800–f1860) y respuesta rápida en curvas (f2150–f2300) y cambio de carril (f1920–f1980). |

### Técnica: estimación en pérdidas breves y recuperación completa (J4)

| Campo | Contenido |
|---|---|
| **Qué** | Contar fotogramas consecutivos sin detección (`missed_frames`): hasta `TRACKING_MAX_ESTIMATED_FRAMES` se mantiene la última posición suavizada con estado `TrackingStatus.ESTIMATED`; al superarlo se borra el historial, se devuelve `None` y al fotograma siguiente se vuelve a buscar en toda la ROI. |
| **Dónde** | `autopilot/tracking.py` · `RightLineTracker.handle_missed_frame`, `RightLineTracker.build_tracked_line`, `RightLineTracker.update` |
| **Por qué** | En una discontinua o ante un fallo puntual de detección (1–3 fotogramas), descartar el seguimiento al instante haría parpadear la línea y obligaría a reiniciar la búsqueda sin motivo. Manteniendo `line_history` durante unos pocos fotogramas, el sistema salva el hueco en `ESTIMATED` y vuelve a engancharse en `DETECTED` en cuanto reaparece la marca; si en cambio la marca ha desaparecido de verdad (cambio de carril), superar el límite limpia el historial para no dejar una línea fantasma y permite recuperar la marca del nuevo carril en el fotograma siguiente. En este vídeo la estimación tiene un coste en el cambio de carril: sin ella (`K = 0`) solo se pierde f1918 y en f1919 ya se coge la marca nueva, mientras que con `K = 3` se mantiene la discontinua vieja hasta f1925 y la marca nueva no se coge hasta f1927 (8 fotogramas ≈ 0,27 s más tarde). Aceptamos ese retraso a cambio de no perder la línea si la detección falla unos pocos fotogramas, algo que en este vídeo —donde f1918 es la única pérdida sin J4— hemos validado con cortes sintéticos. |
| **Situación del vídeo** | Traspaso de carril con pérdida y recuperación (f1918–f1927) y robustez ante huecos breves de detección (probada con cortes sintéticos en recta, paso inferior, curvas cerradas, discontinua y vía de salida). |

### `TRACKING_MAX_ESTIMATED_FRAMES = 3`

| Campo | Contenido |
|---|---|
| **Qué** | Máximo de fotogramas consecutivos sin detección en los que se mantiene la línea en estado `ESTIMATED` antes de darla por perdida (3 fotogramas ≈ 0,10 s a 30 fps). |
| **Dónde** | `autopilot/config.py` → `autopilot/tracking.py` · `RightLineTracker.__init__`, `RightLineTracker.handle_missed_frame` |
| **Por qué** | Tiene dos cotas medidas sobre el vídeo con el Hough actual (25/20/15). Por arriba, al probar K = 0..15 en el cambio de carril, con K ≥ 5 la espera es tan larga que en f1928 el borde derecho de la discontinua vieja (`bottom_x` = 585,0 px) entra en la ventana de asociación del antiguo borde izquierdo (548,2 px en f1922) y vuelve a engancharse a la marca vieja hasta f1941, perdiéndola en f1942 y retrasando la recuperación de la nueva marca hasta f1943 (y un fotograma más por cada incremento de K). Con K = 4 ya no se engancha, pero queda justo en el límite del fallo (recuperación en f1928); bajando a K = 3 dejamos un fotograma de margen de seguridad y recuperamos directamente el borde izquierdo de la nueva marca continua un fotograma antes, en f1927 (`DET=3148`, `EST=5` en f1918, f1921 y f1923–f1925, `LOST=1` en f1926 sobre los 3154 fotogramas). Por abajo, 3 fotogramas (0,10 s) cubren pérdidas breves de detección con margen amplio dentro de la ventana de asociación (38,4 px en `bottom_x` y 32,0 px en `top_x`): tras 3 fotogramas sin detección (salto de 4 entre detecciones reales), el desplazamiento máximo de `bottom_x` es 13,9 px en recta (f100–f400), 14,4 px en paso inferior (f1150–f1300), 21,2 px en la primera curva cerrada (f1350–f1650), 25,3 px en discontinua (f1800–f1860), 25,0 px en la segunda curva cerrada (f2150–f2300) y 22,6 px en la vía de salida (f2500–f2700); inyectando cortes sintéticos de 3 fotogramas cada 4 en esos seis tramos, se reasocia en el 100 % de los casos (289/289). |
| **Situación del vídeo** | Cambio de carril (f1918–f1927), discontinua (f1800–f1860) y curvas cerradas (f1350–f1650, f2150–f2300). |

### Funciones de `tracking.py`

- **`compute_x_at_row`:** prolonga un segmento hasta una fila con la ecuación de la recta que pasa
  por sus dos extremos: x = x1 + (fila − y1)·(x2 − x1)/(y2 − y1).
- **`is_horizontal`:** si y1 = y2 el segmento es horizontal y no corta las filas de referencia
  (dividiría entre cero), así que se descarta antes de proyectar.
- **`compute_line_angle_degrees`:** saca el ángulo de la recta a partir de sus dos cortes usando
  `math.degrees(math.atan2(reference_height, bottom_x - top_x))`. Usamos `atan2` en vez de `atan`
  porque si la línea es vertical (`bottom_x == top_x`) no divide entre cero y devuelve 90° sin más.
- **`project_segment`:** pasa un `Segment` de Hough a un `LineCandidate` con `bottom_x`, `top_x`,
  ángulo y longitud.
- **`is_same_line_group` y `find_closest_group_index`:** miran si un segmento encaja con un grupo
  en `bottom_x`, `top_x` y ángulo; si encaja en más de uno, elige el que tenga menor suma de
  diferencias (`|Δbottom_x| + |Δtop_x|`).
- **`merge_line_candidates`:** junta un segmento nuevo con un grupo haciendo la media ponderada por
  longitud de `bottom_x` y `top_x`, suma las longitudes y recalcula el ángulo.
- **`group_line_candidates`:** ordena primero los segmentos de más largo a más corto para que los
  más largos abran cada grupo y los cortos se peguen a ellos.
- **`is_parallel_double_edge`, `has_parallel_right_edge` y `select_left_edge_candidate`:** detectan
  si dos grupos son los bordes izquierdo y derecho de la misma marca blanca. Si el candidato elegido
  ya tiene un borde paralelo a su derecha, se mantiene (ya es el izquierdo); si no, y tiene uno
  paralelo a su izquierda con al menos la mitad de longitud, pasa al izquierdo.
- **`select_initial_candidate`:** cuando no hay fotograma anterior (`line_history` está vacío), parte
  del grupo más largo y aplica `select_left_edge_candidate` para arrancar sobre el borde izquierdo.
- **`is_within_association_window`, `filter_substantial_candidates`, `select_closest_candidate` y
  `select_associated_candidate`:** buscan los grupos cercanos al último candidato (`previous_line`,
  que recibe `line_history[-1]`), descartan
  fragmentos minúsculos frente al mejor grupo de la ventana, eligen el más cercano y comprueban que
  no quede en el borde derecho de un par paralelo. Si ninguno encaja, devuelven `None`.
- **`compute_smoothed_coordinates`:** calcula la media ponderada linealmente (`1, 2, ..., k`) de
  `bottom_x` y `top_x` sobre las detecciones guardadas en `line_history`.
- **`RightLineTracker.build_line_candidates`, `select_candidate`, `build_tracked_line`,
  `handle_missed_frame` y `update`:** proyectan y agrupan los segmentos, eligen el candidato
  comparando contra la última detección real (`line_history[-1]`) y devuelven la línea suavizada.
  Si no hay candidato válido, `handle_missed_frame` incrementa `missed_frames`: hasta
  `max_estimated_frames` devuelve la última línea suavizada como `ESTIMATED`; al superarlo vacía
  `line_history`, pone `missed_frames` a cero y devuelve `None` para recuperar la línea buscando en
  toda la ROI al fotograma siguiente.

---

## Visualización

En J5 (issue #13) completamos la superposición sobre el vídeo original para que se distinga a simple
vista qué marca seguimos, sobre qué horizontales de referencia se calcula y en qué estado está el
seguimiento (detectada, estimada o perdida). `visualization.py` no toma decisiones: solo dibuja lo
que recibe de `RightLineTracker`.

### `DRAW_DETECTED_COLOR_BGR = (0, 255, 0)` y `DRAW_ESTIMATED_COLOR_BGR = (0, 200, 255)`

| Campo | Contenido |
|---|---|
| **Qué** | Color de la línea seguida en orden BGR: verde para `DETECTED` y ámbar para `ESTIMATED`. Cuando la línea está perdida (`None`) no se dibuja línea. |
| **Dónde** | `autopilot/config.py` → `autopilot/visualization.py` · `resolve_line_color` |
| **Por qué** | Permite distinguir al instante una marca real detectada (verde) de una posición estimada en un hueco breve (ámbar, en J4), contrastando ambos colores sobre el asfalto gris y la marca blanca. El orden es BGR porque es el de los fotogramas de OpenCV. |
| **Situación del vídeo** | Todos; el ámbar se activa en pérdidas breves (J4) y desaparece la línea si se pierde del todo. |

### `DRAW_LINE_THICKNESS = 6`

| Campo | Contenido |
|---|---|
| **Qué** | Grosor en píxeles de la línea seguida. |
| **Dónde** | `autopilot/config.py` → `autopilot/visualization.py` · `draw_tracked_line` |
| **Por qué** | A 1280×720 un grosor de 6 px destaca claramente sin tapar del todo la marca blanca que hay debajo, permitiendo comprobar a simple vista si va pegada al borde izquierdo. |
| **Situación del vídeo** | Todos. |

### `DRAW_LINE_TYPE = cv2.LINE_AA`

| Campo | Contenido |
|---|---|
| **Qué** | Tipo de trazado con antialiasing para líneas y texto. |
| **Dónde** | `autopilot/config.py` → `autopilot/visualization.py` · `draw_reference_rows`, `draw_tracked_line`, `draw_status_text` |
| **Por qué** | Suaviza los bordes de líneas inclinadas y letras. Aquí sí conviene (al contrario que en la máscara de la ROI) porque es solo la imagen de salida para mostrar: ningún cálculo posterior usa estos píxeles. |
| **Situación del vídeo** | Todos. |

### `DRAW_REFERENCE_ROW_COLOR_BGR = (200, 200, 200)` y `DRAW_REFERENCE_ROW_THICKNESS = 1`

| Campo | Contenido |
|---|---|
| **Qué** | Color (gris claro) y grosor (1 px) de las dos horizontales de referencia (`top_row` y `bottom_row`). |
| **Dónde** | `autopilot/config.py` → `autopilot/visualization.py` · `draw_reference_rows` |
| **Por qué** | Permiten ver en todo momento la franja exacta donde se mide la marca y dónde caen `bottom_x` y `top_x`. Un trazo fino y neutro (1 px en gris claro) se ve tanto sobre la zona oscurecida izquierda como sobre el asfalto sin distraer ni competir con la línea principal. Se dibujan incluso cuando `tracked_line` es `None` (usando `compute_reference_row` de `tracking.py`) para que no parpadeen si se pierde la marca. |
| **Situación del vídeo** | Todos. |

### `DRAW_STATUS_DETECTED_TEXT`, `DRAW_STATUS_ESTIMATED_TEXT` y `DRAW_STATUS_LOST_TEXT`

| Campo | Contenido |
|---|---|
| **Qué** | Textos mostrados según el estado: `"Estado: DETECTADA"`, `"Estado: ESTIMADA"` y `"Estado: PERDIDA"`. |
| **Dónde** | `autopilot/config.py` → `autopilot/visualization.py` · `resolve_status_text` |
| **Por qué** | Dejan claro en español el estado del seguimiento sin depender solo del color de la línea. No llevan tildes porque las fuentes Hershey de `cv2.putText` en OpenCV solo dibujan ASCII y pintan `?` con caracteres acentuados. |
| **Situación del vídeo** | Todos. |

### `DRAW_TEXT_COLOR_BGR = (240, 240, 240)`, `DRAW_TEXT_FONT = cv2.FONT_HERSHEY_SIMPLEX`, `DRAW_TEXT_SCALE = 0.7`, `DRAW_TEXT_THICKNESS = 2` y `DRAW_TEXT_ORIGIN = (20, 42)`

| Campo | Contenido |
|---|---|
| **Qué** | Texto discreto en blanco casi puro, tipografía sin remates estándar de OpenCV, escala 0,7, grosor 2 px y posición `(20, 42)` en la esquina superior izquierda. |
| **Dónde** | `autopilot/config.py` → `autopilot/visualization.py` · `draw_status_text` |
| **Por qué** | El vídeo ya trae sus propios rótulos abajo a la izquierda y abajo a la derecha, mientras que la esquina superior izquierda es siempre una zona oscurecida sin información de la calzada. Un texto blanco limpio y sin recuadro mantiene el mismo estilo visual que los rótulos del vídeo, se lee bien tanto al sol como en el paso inferior (f1200) y no añade ruido visual. |
| **Situación del vídeo** | Todos, incluidos paso inferior (f1200) y tramos soleados. |

### Llamadas a OpenCV en `visualization.py`

- **`draw_tracking_overlay(frame, tracked_line)`:** llama a `frame.copy()` al inicio para que todas
  las operaciones de dibujo pinten sobre la copia y la función sea pura (el fotograma de entrada no
  se modifica). Calcula las filas con `resolve_reference_rows` (las toma de `tracked_line` si existe
  o usa `compute_reference_row` si es `None` para no duplicar la fórmula).
- **`cv2.line(img=..., pt1=..., pt2=..., color=..., thickness=..., lineType=...)`:** en
  `draw_reference_rows` traza las dos horizontales de `0` a `frame_width - 1`; en
  `draw_tracked_line` une `(round(bottom_x), bottom_y)` con `(round(top_x), top_y)`. Las `x` son
  `float` y se redondean con `round` porque OpenCV exige puntos enteros; si un corte cae fuera del
  fotograma (como al empezar el cambio de carril), OpenCV recorta la línea al borde sin error.
- **`cv2.putText(img=..., text=..., org=..., fontFace=..., fontScale=..., color=..., thickness=..., lineType=...)`:**
  escribe el texto de estado en la esquina superior izquierda. En OpenCV `org` es la esquina
  **inferior izquierda** de la línea base del texto, por eso `y = 42` deja ~20 px de margen superior.
