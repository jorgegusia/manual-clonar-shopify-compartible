# Manual v4: clonar una tienda Shopify completa de ORIGEN a DESTINO (por CLI) y adaptarla a la marca nueva

Es la memoria de trabajo: qué se hace, en qué orden, qué falló antes y cómo se resolvió.
Sirve para **cualquier** par de tiendas y **cualquier** tema. Está probado en clones reales: una tienda de cartas coleccionables, una de cosmética coreana y una de calzado (ver *Casos*, al final).

**Cómo usarlo:** abrí un chat nuevo con Claude Code, pasale el link de este repo o pegá este README y decile:

> **"Seguí el manual de este README y usá los scripts de `scripts/`. Origen: `XXXX.myshopify.com`. Pedime el acceso al ORIGEN, descargá y analizá todo. Cuando esté listo, pedime el DESTINO, subí todo, compará y corregí en loop hasta que quede idéntica. Después adaptala a la marca nueva. Publicá el tema solo cuando yo diga."**

> **¿Sin acceso a la tienda que querés copiar?** Eso es el **modo B**: [`modo-b/README.md`](modo-b/README.md). Crea una tienda de **ebooks** con el estilo de una tienda de referencia (o el estilo por defecto), el tema según el rubro de tu LLC, imágenes generadas con Nano Banana (API de Google) y políticas con los datos de la LLC.

> **Skills para Claude Code** (carpeta `skills/`): `shopify-clonar-cli` (este manual, modo A) y `shopify-recrear-estilo` (modo B). Para que tu Claude las use, copialas a tu carpeta de skills y abrí un chat nuevo:
> ```bash
> mkdir -p ~/.claude/skills && cp -R skills/shopify-clonar-cli skills/shopify-recrear-estilo ~/.claude/skills/
> ```
> Cuando el repo se actualice, hacé `git pull` y volvé a copiarlas. Si tu acceso es de solo lectura, saltá los pasos de las skills que dicen "actualizar los repos del manual".

Los scripts están en `scripts/` y las consultas GraphQL en `queries/`. Hay que copiarlos a una carpeta de trabajo, por ejemplo `scripts/` dentro de la carpeta del cliente, **separada** de lo descargado. Se corren con `python3 -I`.

---

## Antes de empezar: datos que hay que tener listos

Completá `plantilla-datos-tienda.md` (está en este repo) y pasásela a Claude junto con el pedido. Los valores de abajo son **ejemplos inventados**: reemplazalos por los tuyos.

| Dato | Ejemplo | Para qué se usa |
|---|---|---|
| Tienda de **origen** (`.myshopify.com`) | `tienda-origen.myshopify.com` | Descargar todo |
| Tienda de **destino** (`.myshopify.com`) | `tienda-destino.myshopify.com` | Subir todo |
| Cuenta dueña de cada tienda | `dueno-origen@ejemplo.com` / `dueno-destino@ejemplo.com` | Logins del CLI (los hace el usuario en el navegador) |
| Moneda del destino (igual al origen) | `GBP` | Que no se redondeen precios |
| Dominio público del destino | `glowbeauty.com` | Links, emails, verificación en vivo |
| **Nombre de la marca nueva** | `Glow Beauty` | Reemplaza a la marca vieja en páginas, políticas, footer y fichas |
| **Empresa legal** (razón social) | `EJEMPLO COMMERCE LLC` | Políticas, Legal Notice, footer |
| Dirección legal | `123 Example St, Suite 100, Springfield, NM 87500, USA` | Políticas, Contact, footer |
| Teléfono | `+1 000 000 0000` | Políticas |
| **Email de soporte** | `support@glowbeauty.com` | Reemplaza todos los emails viejos |
| Logo (fondo claro y oscuro) | `logo-negro.svg`, `logo-blanco.svg` | Header (y página de contraseña) |
| Favicon | `favicon.svg` (cuadrado) | Pestaña del navegador |
| Políticas (PDF o texto) | `Politicas.pdf` | Reembolso, privacidad, términos, envíos, contacto, Legal Notice |
| Archivos locales (opcional) | Matrixify, zip del tema, CSV | Solo para comparar: verificar de qué tienda y fecha son |

> Si falta algún dato, Claude lo pregunta. **Nunca** se le pasan contraseñas: los logins los aprueba el usuario en el navegador.

---

## 0. Reglas para Claude (leer antes de empezar)

1. **Orden fijo:** primero el ORIGEN completo (acceso, descarga y análisis). Recién después el DESTINO (acceso, comparación, subida, verificación). Después la ADAPTACIÓN a la marca y al final la publicación, con OK del usuario.
2. **Todo por Shopify CLI.** No depender del conector MCP de Shopify, que se invalida seguido.
   - Tema: `shopify theme pull / push / list / publish / rename`.
   - Datos: `shopify store auth` + `shopify store execute` / `shopify store bulk execute` (GraphQL Admin API).
3. **Nunca crear a ciegas en el DESTINO.** Siempre exportar el destino y **compararlo** con el origen, y subir solo lo que falta o difiere. En los dos casos reales el destino ya tenía datos de importaciones anteriores.
4. **Saber de dónde viene cada diferencia antes de decidir.** Que algo difiera en el destino **no prueba** que lo hayan editado a mano: en un caso real, las "ediciones" eran restos de un Matrixify viejo de **otra** tienda. Preguntar o revisar el Import Result antes de "respetarlo" o pisarlo.
5. **Si el usuario da archivos locales** (zip de tema, Matrixify, CSV), **verificar de qué tienda y de qué fecha son** antes de usarlos:
   - Matrixify: hojas `Shop` / `Export Summary`, columna `Shopify Domain`.
   - Tema: comparar el zip con un `theme pull` fresco.

   En un caso real eran de otra tienda y de 3 semanas antes. Se descargó todo de nuevo desde el origen.
6. **Loop:** subir, re-exportar el destino, comparar (`compare.py`), corregir y repetir hasta que diga **NINGUNA**.
7. **Carpeta de trabajo:** la que indique el usuario, con subcarpetas `tema/`, `imagenes-tema/`, `videos-tema/`, `datos/` y `politicas/`. Los scripts van aparte. No pisar los archivos originales del usuario.
8. **Acciones públicas o irreversibles solo con OK explícito:** publicar el tema, borrar o desactivar descuentos, borrar cualquier cosa, quitar la contraseña. Si el clasificador de permisos de Claude Code bloquea algo (por ejemplo, tocar descuentos), **no buscarle la vuelta**: explicarle al usuario cómo hacerlo en el admin.
9. **`ETIMEDOUT` en `store bulk execute` con mutaciones: NO reintentar a ciegas.** El corte puede ser solo del CLI y la operación seguir corriendo en Shopify. Antes de reintentar: `query{ currentBulkOperation(type:MUTATION){ status objectCount createdAt } }`. Si está `RUNNING` o `COMPLETED` con la cantidad esperada, esperar o seguir; reintentar solo si la última operación no es la tuya. Reintentar un productSet creó 1.413 productos duplicados (handles con sufijo). **Usar `scripts/bulk_mutation.py`** para todos los bulks con mutaciones: hace ese chequeo solo (espera la operación en curso y baja su resultado, o reintenta si Shopify no la recibió).
10. **Comandos del CLI desde Bash:** agregar siempre `< /dev/null`, porque si no a veces se cuelgan esperando input. En macOS no existe `timeout`. En zsh una variable con varios IDs **no** se separa sola en un `for`: listar los IDs explícitos o usar Python.
11. **Logins (CLI y `store auth`):** correrlos en una pestaña de Terminal **visible**. Pegarle al usuario en el chat la **URL completa y el código** (usa varios perfiles de navegador). `store auth` no imprime el link: usar `scripts/capturar-link-auth.sh` desde el principio. Avisar que se vencen en pocos minutos. Si son dos autorizaciones, pedirlas **de a una**.
12. **Responder en español, con lenguaje simple.** El usuario no es técnico: explicar qué significa cada decisión ("igual al origen" = qué se borra o cambia).

---

## 1. Herramientas

```bash
node -v
```
```bash
shopify version
```
```bash
shopify commands | grep "store execute"
```
Si falta algo: Node LTS y `npm install -g @shopify/cli@latest`. La versión del CLI tiene que traer `store auth / store execute / store bulk execute`.

El aviso `npm error ... root-owned files` del auto-update del CLI es inofensivo y se ignora.

---

## 2. ORIGEN: acceso

Pedir el dominio `.myshopify.com`, que está en la URL del admin: `admin.shopify.com/store/ESTE-NOMBRE`. Si el usuario pasa un dominio sin decir si es origen o destino, **confirmarlo**.

### 2.1 CLI (tema)
```bash
shopify theme list --store ORIGEN.myshopify.com
```
**"Looks like you don't have access to this dev store"** casi siempre significa que el CLI tiene **cacheada la sesión de otra cuenta**:
```bash
shopify auth logout && shopify theme list --store ORIGEN.myshopify.com
```
El usuario inicia sesión con la cuenta **dueña** de esa tienda. Cada tienda nueva suele ser de otra cuenta, así que en cada cambio de tienda hay que hacer logout + login.

### 2.2 API (datos), solo lectura
```bash
shopify store auth --store ORIGEN.myshopify.com --scopes read_products,read_files,read_content,read_online_store_pages,read_online_store_navigation,read_publications,read_inventory,read_themes,read_legal_policies,read_metaobjects,read_metaobject_definitions,read_discounts,read_markets
```
`store auth` **no imprime el link**: lo abre en el navegador. Si el usuario no lo ve, usar `scripts/capturar-link-auth.sh` (ver 4.2).

---

## 3. ORIGEN: descargar y analizar TODO

### 3.1 Tema publicado
```bash
shopify theme list --store ORIGEN.myshopify.com --json
```
```bash
shopify theme pull --store ORIGEN.myshopify.com --theme ID_LIVE --path tema
```

### 3.2 Imágenes y videos del tema
Los `shopify://shop_images/...` y `shopify://files/videos/...` **no viajan con el tema**:
```bash
grep -rhoE 'shopify://shop_images/[^"\\]+' tema/templates tema/sections tema/config | sort -u | sed 's#shopify://shop_images/##' > imagenes-tema/lista.txt
grep -rhoE 'shopify://files/videos/[^"\\]+' tema/templates tema/sections tema/config | sort -u
```
- **Imágenes:** se bajan con `curl -sL` desde `https://ORIGEN.myshopify.com/cdn/shop/files/<nombre>` (verificar el código 200).
  - Si alguna da **404**, puede que tampoco exista en el origen y que ya se vea vacía ahí. Confirmarlo con la lista de Files.
  - Buscarla en la tienda "madre" si la hay. En un caso real, 7 de 9 faltantes estaban en la tienda madre.
- **Videos:** sus URLs (`originalSource.url`) salen del bulk de Files (3.3). Se bajan con curl y **se suben por CLI** con `upload_videos.py`. Ya **no** hace falta el paso manual.

### 3.3 Datos (bulk export)
```bash
shopify store bulk execute -s ORIGEN --query-file queries/q_prod.graphql  --watch --output-file datos/productos-origen.jsonl
shopify store bulk execute -s ORIGEN --query-file queries/q_col.graphql   --watch --output-file datos/colecciones-origen.jsonl
shopify store bulk execute -s ORIGEN --query-file queries/q_files.graphql --watch --output-file datos/archivos-origen.jsonl
shopify store execute      -s ORIGEN -j --query-file queries/q_pages_menus.graphql --output-file datos/pages-menus-origen.json
shopify store execute      -s ORIGEN -j --query-file queries/q_shop.graphql        --output-file datos/shop-origen.json
```
Políticas públicas para comparar: `/policies/refund-policy`, `privacy-policy`, `terms-of-service`, `shipping-policy`, `contact-information` y `legal-notice`. Muchas tiendas tienen las políticas como **páginas** y no como políticas formales.

### 3.4 Análisis (reportar al usuario en una tabla)
- Cantidades: productos (activos / ocultos), variantes, imágenes, colecciones (manuales / automáticas), páginas, menús e ítems.
- **Moneda.** Va a ser crítica en el destino.
- **Metacampos de tipo `file_reference` / `list.file_reference`:** esos archivos tienen que existir en el destino **antes** que los productos. Ver 5.3.
- **Definiciones de metacampos** y si las colecciones automáticas usan reglas por metacampo.
- **Videos** del tema e **imágenes que faltan** incluso en el origen.
- Descuentos, redirecciones y canales de venta. Canales de cada producto y colección: `queries/q_pubs.graphql` y `queries/q_colpubs.graphql` (bulk).
- Comparación con los archivos locales del usuario, si los dio (tienda y fecha).

---

## 4. DESTINO: acceso y chequeos

### 4.1 CLI
```bash
shopify auth logout && shopify theme list --store DESTINO.myshopify.com
```

### 4.2 API (lectura y escritura)
```bash
shopify store auth --store DESTINO.myshopify.com --scopes read_products,write_products,read_files,write_files,read_content,write_content,read_online_store_pages,write_online_store_pages,read_online_store_navigation,write_online_store_navigation,read_publications,write_publications,read_inventory,write_inventory,read_themes,write_themes,read_legal_policies,write_legal_policies,read_metaobjects,write_metaobjects,read_metaobject_definitions,write_metaobject_definitions,read_discounts,write_discounts,read_locations,read_markets,write_markets,read_locales,write_locales
```
- **Pedir todos los permisos de una vez**, incluidos los de descuentos, `read_locations` (para cargar el stock) y `read_markets` (para comparar los mercados). Agregar permisos después obliga a re-autorizar y puede **cortar la sesión del CLI de temas** (error 401 *"Service is not valid for authentication"*). En ese caso: `shopify auth logout` + login de nuevo.
- Si el usuario no ve la página o se le vence (*"Timed out waiting for OAuth callback"*):
  ```bash
  sh scripts/capturar-link-auth.sh DESTINO.myshopify.com <scopes>
  ```
  ```bash
  cat /tmp/opened-urls.log
  ```
  Pasarle ese link. Tiene que aprobarlo **en la misma Mac y rápido**.
- Los cortes de red (`ETIMEDOUT`) pasan. Reintentar generando un código nuevo.

### 4.3 Chequeos ANTES de subir
1. **Moneda del destino = moneda del origen.** Si no, el usuario la cambia **antes** de importar, en Configuración → Detalles de la tienda. En un caso real el destino estaba en **PYG**, y Shopify redondeó 1.493 precios (£14.95 → 15). Se corrige con `build_prices.py` (6.2).
2. **Qué hay ya cargado:** exportar el destino con las mismas consultas y correr `compare.py`.
3. **Si el usuario ya importó un Matrixify,** pedirle el `Import_Result_*.xlsx` y leerlo con `scripts/xlsx2json.py`. Mirar **de qué tienda** era el archivo.

---

## 5. DESTINO: subir (en este orden)

### 5.1 Tema, sin publicar
```bash
shopify theme push --store DESTINO.myshopify.com --unpublished --theme "NOMBRE (clon)" --path tema --json
```
- Es **normal** el error `Setting 'video_full' value does not point to an applicable shopify-hosted video resource`. Significa que `templates/index.json` **no se guardó** y que la home va a dar 404. Se corrige en 5.4.
- **Verificar:** `theme pull` del tema nuevo a una carpeta temporal y `diff -rq` contra el original. Solo puede diferir `AGENTS.md`, que no es del tema.
  - También es normal que falten en `config/settings_data.json` los **app embeds** (bloques `shopify://apps/...`) de apps que el destino todavía no tiene: Shopify los descarta. Cuando el usuario instale esas apps, volver a subir `config/settings_data.json`.
  - Y que se borren settings que la sección ya no declara en su schema (ej. `pattern_*`): no cambian nada visible.

### 5.2 Definiciones de metacampos, ANTES de colecciones y productos
Sin definición, las colecciones automáticas con reglas `PRODUCT_METAFIELD_DEFINITION` **no se crean**. Matrixify da *"Metafield Definition [...] not found"*.

Crear cada una con `metafieldDefinitionCreate`, con el mismo namespace, key, name y type, `ownerType: PRODUCT`, `access.storefront: PUBLIC_READ`. Si se usa en reglas de colecciones, agregar `capabilities.smartCollectionCondition.enabled: true`. Al crearlas, Shopify adopta los valores ya existentes: verificar que `metafieldsCount` coincida.

### 5.3 Archivos: imágenes de metacampos y del tema, y videos
```bash
python3 -I scripts/classify_files.py datos/archivos-origen.jsonl datos/productos-origen.jsonl imagenes-tema/lista.txt datos/archivos-a-subir.json
python3 -I scripts/upload_images.py DESTINO.myshopify.com datos/archivos-a-subir.json datos/mapa-archivos.json
python3 -I scripts/upload_videos.py DESTINO.myshopify.com videos-tema datos/mapa-videos.json
```
- Las **fotos de producto no se suben aparte**: viajan con cada producto y si no se duplicarían en Files.
- `mapa-archivos.json` (id origen → id destino) es **imprescindible**: los metacampos `file_reference` guardan IDs, y los IDs del origen no existen en el destino.
- **Videos:** Shopify **rechaza** `fileCreate` con una URL de video. Por eso `upload_videos.py` hace staged upload: pide el espacio de subida, manda el archivo con POST y después hace `fileCreate`.
- **Verificar:** cantidad, sin duplicados (un reintento por timeout puede duplicar) y `fileStatus: READY`.

### 5.4 Re-subir la home cuando los videos estén READY
```bash
shopify theme push --store DESTINO.myshopify.com --theme ID --only templates/index.json --path tema --json
```
Tiene que terminar sin `errors`.

### 5.5 Productos
**Opción A (CLI, recomendada):**
```bash
python3 -I scripts/build_productset.py datos/productos-origen.jsonl datos/destino-productos.jsonl --map datos/mapa-archivos.json --location gid://shopify/Location/ID_DESTINO
python3 -I scripts/bulk_mutation.py DESTINO datos/destino-productos.jsonl datos/productset-result.jsonl 'mutation($input: ProductSetInput!){ productSet(input:$input){ product{ id handle } userErrors{ field message code } } }'
```
- **Foto de cada variante** (ej. una por color): `q_prod.graphql` trae `image { url }` de cada variante y `build_productset.py` la asigna con `file` (la misma URL que en `files`). Sin eso, al elegir un color no cambia la foto.
- **Stock:** con `--location` (ID de la ubicación del destino, `locations(first:5){nodes{id name}}`) se carga el `inventoryQuantity` del origen en las variantes con seguimiento de stock.
- Verificar `referencias de archivo sin mapear: 0`. Con el resultado se arma `mapa-productos.json` (`{handle: id}`).
- **Publicar** en los canales (bulk `publishablePublish`): lo creado por API **no se publica solo**. Usar los mismos canales que el origen, si existen en el destino.

**Opción B (Matrixify, la hace el usuario):** exportar **del ORIGEN y en el momento**, importar en el destino y pasar el Import Result (ver la tabla de errores).

### 5.6 Colecciones
```bash
python3 -I scripts/sync_collections.py DESTINO datos/colecciones-origen.jsonl datos/colecciones-destino.jsonl datos/mapa-productos.json <publicationId-Online-Store>
```
Crea las manuales que faltan (y las publica) y deja los mismos productos **en el mismo orden**. También crea las **automáticas** que faltan con sus mismas reglas (los productos entran solos). Las que tienen reglas por metacampo las avisa para crearlas a mano. Tarda ~13 s por colección: con muchas, correrlo en segundo plano. Las automáticas se crean con `collectionCreate` + `ruleSet`, con `conditionObjectId` = ID de la definición del metacampo **en el destino**.

### 5.7 Páginas, menús, políticas, redirecciones
- **Páginas:** comparar `title`, `body`, `isPublished` y `templateSuffix`. Las faltantes con `pageCreate` y las vacías con `pageUpdate`.
  - `data-sharing-opt-out` la genera Shopify en cada tienda: no tocarla.
  - Las diferencias de codificación (`&quot;` vs `"`) no cuentan.
- **Menús:** `python3 -I scripts/sync_menus.py DESTINO datos/pages-menus-origen.json main-menu,footer,...`. Reasigna cada ítem al recurso del destino por handle. **No** sincronizar `customer-account-main-menu`, porque sus URLs llevan el ID de cada tienda.
  - Los ítems de tipo **política** (`SHOP_POLICY`) se reasignan por tipo. Si la política todavía no existe en el destino (ej. privacidad en gestión automática) el menú falla con *"shop_policy not found"*: cargar primero las políticas y después los menús.
- **Políticas:** `shopPolicyUpdate` con `type` REFUND_POLICY, PRIVACY_POLICY, TERMS_OF_SERVICE, SHIPPING_POLICY, CONTACT_INFORMATION o LEGAL_NOTICE.
  - La **de privacidad** falla si está en gestión automática (*"Automatic management for Privacy Policy must be turned off"*). La desactiva el usuario en Configuración → Políticas → Privacy policy.
  - "Purchase options cancellation policy — Required" solo aplica si se venden suscripciones o preventas.
- **Redirecciones:** `urlRedirectCreate` para las que falten.
- **Descuentos:** exportarlos con `queries/q_discounts.graphql` y copiarlos con `python3 -I scripts/sync_discounts.py DESTINO datos/descuentos-origen.json` (reasigna colecciones y productos por handle; cargar después de las colecciones). Comparar con el origen. Los que vinieron de importaciones viejas se **desactivan**, y lo hace el usuario si el clasificador lo bloquea. Ojo con los **automáticos**: aplican a todas las compras sin código.

---

## 6. Verificar y corregir en loop

### 6.1 Comparación completa
Re-exportar el destino (3.3 con `-s DESTINO`) y correr:
```bash
python3 -I scripts/compare.py datos/productos-origen.jsonl datos/productos-destino.jsonl datos/colecciones-origen.jsonl datos/colecciones-destino.jsonl datos/mapa-archivos.json
```
Tiene que decir **NINGUNA** en productos y en colecciones. En las colecciones **automáticas** que no son de orden manual (ej. "más relevantes") solo compara qué productos tienen: ese orden lo calcula Shopify y no se puede fijar. Compara título, estado, plantilla, variantes, precios, imágenes, metacampos (incluido `file_reference` mapeado) y los productos y su orden en cada colección.

### 6.2 Precios (si la moneda estuvo mal)
```bash
python3 -I scripts/build_prices.py datos/productos-origen.jsonl datos/productos-destino.jsonl datos/precios.jsonl
shopify store bulk execute -s DESTINO --allow-mutations --variable-file datos/precios.jsonl --watch --output-file datos/precios-result.jsonl -q 'mutation($productId: ID!, $variants: [ProductVariantsBulkInput!]!){ productVariantsBulkUpdate(productId:$productId, variants:$variants){ productVariants{ id price } userErrors{ field message } } }'
```
Volver a correr `build_prices.py`: tiene que dar 0.

### 6.3 Canales y tienda en vivo
- Revisar `publishedOnPublication` de productos y colecciones contra el origen. Los "free gift" suelen estar solo en Online Store, a propósito.
- Probar `/`, una colección, un producto y una página. Si hay contraseña, todo redirige a `/password`.
- **Comparar el texto visible** del origen en vivo contra la vista previa del destino. La vista previa necesita cookies, porque redirige y pierde el `preview_theme_id`:
  ```bash
  curl -s -c cj -b cj -L -o destino.html "https://DESTINO.myshopify.com/products/HANDLE?preview_theme_id=ID"
  ```
  Sacar las etiquetas y hacer `diff` con la misma página del origen.
  - Si curl recibe *"Verifying your connection..."* (anti-bots de Shopify, aun con user-agent de navegador), comparar con el navegador integrado: `fetch()` de cada página desde la propia tienda, sacar `innerText` y comparar cantidad de líneas y textos clave (copyright, selector de países, "Taxes included").
  - **"Taxes included"** en el origen y no en el destino = el destino no tiene los impuestos incluidos en el precio. Lo activa el usuario en Settings → Taxes and duties (o en el mercado). Lo típico que queda: el nombre de la tienda ("My Store") y el **selector de países** si los mercados del destino no son los mismos que los del origen.

---

## 7. ADAPTAR a la marca nueva (después de clonar)

El clon trae textos, emails y datos legales de la tienda vieja. Hay que buscarlos y adaptarlos con los datos que dé el usuario: marca, email (ej. `support@DOMINIO.com`), empresa, dirección y teléfono.

1. **Buscar el texto visible viejo** en el HTML en vivo, sin etiquetas:
   ```bash
   curl -sL https://DOMINIO/pages/x | sed 's/<[^>]*>/ /g' | grep -oiE "MarcaVieja|email-viejo|ciudad-vieja"
   ```
   - Si **todas** las páginas muestran lo mismo, viene del **header o footer**.
   - Ignorar nombres internos: clases CSS `marcavieja-*`, archivos `marcavieja-*.png`, comentarios del código y el campo *vendor* de los productos.
2. **Dónde suele estar:**
   - **Tema:** barra de anuncio (`header-group.json`), footer (bloque de **contacto**: dirección y email; **copyright**, que suele estar en un **bloque** y no en la sección), `templates/product.json` (bloques de garantía y "Shipping & Return") y popup de bienvenida.
   - **Páginas:** contact, about-us, brand-story, disclaimer y cs-center (FAQ).
   - **Políticas:** las 6.
   - Para editar los JSON del tema usar `scripts/edit_theme_json.py`, que preserva el comentario `/* */` del inicio, y después `theme push --only <archivo> --allow-live`.
3. **Políticas desde un PDF del usuario:** extraer el texto con PDFKit de macOS (no hay `pdftoppm`):
   ```bash
   osascript -l JavaScript -e 'ObjC.import("PDFKit"); var d=$.PDFDocument.alloc.initWithURL($.NSURL.fileURLWithPath("/ruta.pdf")); var o=[]; for(var i=0;i<d.pageCount;i++){o.push(ObjC.unwrap(d.pageAtIndex(i).string))} o.join("\n")'
   ```
   - Armar el HTML a mano: la extracción desordena las viñetas. Reemplazar marca y email y dejar igual empresa, dirección y teléfono, salvo que el usuario diga otra cosa.
   - Guardar cada política en `politicas/*.html` y cargarla con `shopPolicyUpdate`.
4. **Coherencia:** si las políticas nuevas contradicen otras páginas (FAQ, acordeón de devoluciones de la ficha), alinear esas páginas con las políticas o resumirlas con link a la política.
5. **Logo y favicon (SVG del usuario):**
   - Convertirlos a PNG con `sips -s format png -z ALTO ANCHO archivo.svg --out archivo.png`. El tema declara el favicon como PNG de 32×32.
   - Subirlos con `upload_videos.py <tienda> <carpeta> <hecho.json> IMAGE` (staged upload).
   - Asignarlos: el logo del header suele ser un setting de la **sección** del header (`sections.<header>.settings.logo`); el favicon y el logo general van en `config/settings_data.json` (`current.favicon`, `current.logo`).
   - Logo **negro** si el header es blanco: mirar el `background` en el CSS del header.
6. **Nombre interno del tema:** `shopify theme rename --theme ID --name "Marca"`.
7. **Lo que NO se puede por API:** el **nombre de la tienda**, que se ve en la pestaña del navegador, los emails y el checkout. Lo cambia el usuario en `admin.shopify.com/store/<tienda>/settings/general` → Store details. Lo mismo el *Homepage title* (Online Store → Preferences).

---

### 7.x Checkout externo heredado, canal Shop, marca y checkout (aprendido 2026-11-25)
**Checkout externo heredado.** El tema del origen puede traer scripts de checkout externo (`uruscrm.com/checkout.js`, bloque
`__opsCheckoutBoot` / `stripe-ops-intelligence`, `primescale`) **con las claves de la tienda de origen**: en el destino los pagos
irían a la cuenta del origen. Buscarlos siempre (`grep -nE "uruscrm|stripe-ops|primescale|__opsCheckout" layout/theme.liquid`),
avisar al usuario y preguntar. Si quiere el checkout nativo de Shopify: borrar el `<script src=...uruscrm...>` y el bloque `<script>`
de `__opsCheckoutBoot`, y verificar que el botón del carrito lleve a `/checkouts/...` de Shopify.

**Productos "regalo" y "suscripción" heredados (aprendido 2026-12-13).** Catálogos copiados de marcas grandes
traen productos internos: **[GIFT]** (regalo que una app agrega a $0; en el clon quedan con precio, en búsqueda y colecciones,
y se cobran) y **[Subscr.]** (copias más caras para una app de suscripciones), además de copias de apps de regalos a $0
(`*-sca_clone_freegift`, tag `bogos-gift`) que cualquiera se lleva gratis si la app no está. Al clonar: contarlos y, con OK,
[GIFT] → UNLISTED (sirven para armar regalos), [Subscr.] y los de $0 → DRAFT. No renombrarlos: casi todos son copias de un producto normal.

**Qué cobra un checkout externo.** No suponerlo: armar un carrito con un descuento puesto (curl o la página `/cart.js`, sin el JS de
la tienda) y comparar `line_price` con `original_line_price`. **Hurry Payments** usa `line_price`, que ya trae repartidos los
descuentos de carrito de Shopify: los códigos y descuentos automáticos SÍ llegan. Promo escalonada estándar ("10 OFF desde 30 +
regalo desde 60"): skill `shopify-oferta-popup`. No subir `layout/theme.liquid` sin bajarlo antes: el usuario puede haber pegado
ahí el script del checkout desde el admin.

**Tienda en Shop (canal "Shop" ya instalado).** Todo por API salvo la marca:
1. Publicar en la publicación "Shop" los mismos productos y colecciones que en la tienda online (`publishablePublish`, bulk
   con `bulk_mutation.py`). La publicación se busca con `publications { id name }`.
   **No publicar en Shop** (Shop los marca como "no elegibles" o "prohibidos" y frenan la tienda): productos a **$0** (regalos
   que el carrito agrega solo, tipo "Free gift"), **tarjetas de regalo** y **seguros/protección de envío** (ej. "Upcart -
   Shipping Protection"). Siguen en la tienda online. Si ya están: `publishableUnpublish` solo de la publicación "Shop".
   Ver el aviso de Shop por producto: bulk con `feedback { summary details { app { title } messages { message } } }`
   (no todos los marcados traen aviso: revisar también por tipo y precio).
2. **Categoría de Shopify** en cada producto (`productUpdate(product:{id, category})`, bulk). Buscar IDs con
   `taxonomy { categories(search:"...") }`. **La búsqueda responde en el idioma del admin** (con admin en español, buscar
   "juegos de cartas", "coleccionables"…). TCG: cartas/cajas/sobres/mazos/gradeadas → `ae-2-2-3-3` (cromos coleccionables no
   deportivos); fundas/carpetas/tapetes/acrílicos → `tg-2-6` (accesorios para juegos de cartas). Gift cards sin categoría.
3. **Políticas** con los datos del DESTINO (`shopPolicyUpdate`): REFUND_POLICY, SHIPPING_POLICY, CONTACT_INFORMATION,
   TERMS_OF_SERVICE (la de privacidad suele ser automática). Sacar plazos y condiciones de las páginas de la tienda; email,
   dirección y teléfono de `shop { contactEmail billingAddress {...} }`. Guardarlas en `politicas/*.html`.
4. **Imágenes de marca:** `python3 scripts/armar_marca_shop.py --logo ... --icono ... --productos ... --salida marca-shop/`
   (logo sobre el color de marca, logo para checkout con lo blanco pasado a oscuro, logo cuadrado, portada 1920×1080) y
   subirlas a Files con `upload_videos.py ... IMAGE`.
5. **Lo que hace el usuario (sin API):**
   - **Nombre de la tienda** (Shop, checkout y la política de privacidad lo muestran): `admin.shopify.com/store/<tienda>/settings/general`.
   - **Configuración → Marca** (logo, logo cuadrado, portada, colores, eslogan ≤80, descripción breve ≤150):
     `.../settings/brand`, eligiendo las imágenes que ya están en Archivos. Darle los textos y colores listos para pegar.
   - **Logo del checkout:** `checkoutBrandingUpsert` (permisos `read/write_checkout_branding_settings`) solo funciona en
     **Plus o tienda de desarrollo**; en Basic da *Access denied… must be on a Plus plan*. Ahí: Configuración → Checkout →
     Personalizar → Logotipo, elegir `logo-checkout.png` de Archivos. No pedir ese permiso en tiendas Basic.
   - Revisar `.../apps/shop` por requisitos pendientes. La aparición en la app Shop la revisa Shopify (días).
6. Verificar: `/policies/<tipo>` en inglés, el checkout con el nombre nuevo y Shop Pay en el pago exprés.

### 7.y Segundo mercado con el MISMO NÚMERO en otra moneda (ej. Reino Unido en libras) (aprendido 2026-11-25)
Pedido típico: "$49.99 en EE.UU. → £49.99 en Reino Unido, sin conversión automática" y "$25 de descuento en EE.UU., £25 en UK".
1. **Precios fijos:** `python3 -I scripts/precios_fijos_mercado.py TIENDA --mercado <id> --moneda GBP` (crea catálogo + lista de
   precios y carga price/compareAt de todas las variantes). Con **productos nuevos o cambios de precio, volver a correrlo** con
   `--lista <id>`: si no, esas variantes se convierten con la cotización (+ IVA y aranceles en Managed Markets).
2. **Managed Markets** (`priceInclusions` DDP / adaptive pricing): acepta listas de precios fijos, pero **no** tipo de cambio manual
   (`ADAPTIVE_PRICING_REQUIRES_LOCAL_CURRENCIES`). Los productos nuevos tardan en ser aprobados para el país y los de **$0 (regalos)
   nunca** quedan disponibles: en el tema `all_products['regalo']` llega sin variantes ni imagen.
3. **Códigos por mercado:** el código existente → `context:{markets:{add:[mercado EE.UU.]}}`. Uno nuevo para UK (ej. `WELCOME25UK`)
   con `context` del mercado UK. El monto se guarda en USD y Shopify lo convierte con su cotización: medir en un carrito de UK
   (`cart.js` → `cart_level_discount_applications[].total_allocated_amount`) y ajustar monto y mínimo para que den £25.00 / £100
   exactos (ej. 1 USD = 0,7713 GBP → $32.41 y mínimo $129.64). La cotización se mueve: revisarlo de vez en cuando.
4. **Tema:** buscar `shop.currency`, `currency !==`, "USD only" en snippets: carritos de temas clonados suelen **bloquear el pago en
   otra moneda** ("This bag checks out in USD only"). Permitir cualquier moneda; textos de envío/topes por país con
   `localization.country.iso_code`; formatear con la moneda del visitante (`Shopify.currency.active`). Proteger los `image_url` de
   productos que pueden no estar en el mercado (`{% if x.variants.first.id and x.featured_image %}`) o el JS del carrito se rompe.
   Ocultar fuera de EE.UU. los avisos con "$" o "US shipping". El pop-up de email cambia de código/moneda por país (skill shopify-oferta-popup).
   **Sin Shopify Payments activo no hay libras** (aprendido 2026-12-29): `marketUpdate` da `MULTIPLE_CURRENCIES_NOT_SUPPORTED` y
   `priceListCreate` da `CURRENCY_NOT_SUPPORTED`. **Cotización sin carrito:** crear un producto borrador de 10000, leer
   `contextualPricing(context:{country:GB})` y borrarlo (ej. 7972 → 0,7972): el monto calculado así dio £25.00 exactos en el carrito.
   **Montos escritos en textos** ("from $50"): en `layout/theme.liquid`, `content_for_layout | replace` solo para GB; el pie va aparte.
   **Carritos por API sin token** (`/api/VERSION/graphql.json`, `cartCreate` con `discountCodes`): prueban cada código en cada país; con
   contraseña puesta responde "Online Store channel is locked".
5. **Probar como cliente de cada país** (POST `/localization` con `country_code`): pop-up, carrito (botón habilitado, moneda, aviso de
   mínimo, descuento), checkout (`/checkouts/.../en-gb` con £ y el código) y que el código de un país NO funcione en el otro.
6. **Pedidos del mercado con Managed Markets** (aprendido 2026-11-28): llegan **"Autorizado" + "En espera"** y por API dan
   `capturable: false` — no se pueden cobrar a mano. Es normal: Managed Markets revisa fraude/aranceles (≈5 min) y, en **tiendas nuevas,
   los deja esperando que el dueño los ACEPTE en el admin** (abrir el pedido → aceptar / "Release hold"); tiene **7 días** o se
   cancelan y se libera la tarjeta. Después se cobran solos (si la captura es automática: verlo en los pedidos de EE.UU., que
   tienen CAPTURE enseguida) y se envían **comprando la etiqueta de Managed Markets en el admin** (no con transportista propio).
   Ver pedidos: `read_orders` (`risk { recommendation assessments { riskLevel facts } }`, `transactions`).

### 7.z Venta por pedido con seña y ticket de seguimiento (aprendido 2026-12-17)
- **Seña sin Shopify Payments ni Plus:** variantes `Talle × Pago` ("Pago total" / "Seña 50%"); el precio de la variante Seña es lo que se cobra hoy. Sirve con cualquier pasarela. El saldo va como propiedad de la línea y se ve en carrito y checkout.
- **Envío: ahora manda el MERCADO.** `deliveryProfileUpdate` responde sin errores pero el checkout sigue mostrando la tarifa vieja ("Standard, 3 a 5 días"). Hay que cambiar `market.delivery.shipping.optionDefinitions` con `marketUpdate` (`scripts/envio_mercado.py`) y verificar en el checkout o en `/cart/shipping_rates.json`.
- **Ticket de seguimiento:** metaobjeto con estado, pagado y saldo. NO activar sus páginas web (`renderable`/`onlineStore`): Shopify las publica en `sitemap_metaobject_pages_1.xml` y cualquiera puede listar los pedidos. Mostrarlo con la plantilla `search.ticket.json` (`/search?view=ticket&q=CODIGO`) leyendo `metaobjects.ticket[codigo]`.
- **Crear el ticket solo:** Shopify Flow, "Pedido pagado" → "Send Admin API request" (`metaobjectCreate`). Pendiente de probar con un pedido real.
- **Tema:** una sección con `link_list` cuyo `default` no sea `main-menu` o `footer` se descarta en silencio al crear el tema; comparar archivos locales y remotos después de subirlo.

### 7.w Resolution Centre y Dispute Center (aprendido 2026-12-29)
Dos páginas de atención: una de tickets sin cuenta y otra de disputas para clientes con pedido.
- **Formularios heredados:** antes de publicar un clon, buscar `formspree`, `workers.dev`, `/apps/` y `action="http` en tema y páginas: los datos de los clientes pueden estar yendo a otra tienda. Se reemplazan por el formulario de contacto nativo (`form_type=contact`), que llega al email de la tienda.
- **Disputas:** exigen sesión y pedido; el plazo se cuenta desde la compra, así que tiene que cubrir la entrega más los días de devolución de la política.
- **Página de reembolsos vieja que depende de una app:** ocultarla (no borrarla) y redirigir su link, con OK del usuario.
- El envío real lo prueba el usuario: el captcha de Shopify frena al navegador automático.

### 7.v Réplica de una tienda ajena sin acceso, para un producto físico (aprendido en enero de 2027)
- **Qué se copia:** orden y función de las secciones, distribución, paleta y letra equivalentes, mecánica de packs y ángulos de venta. **Qué no:** marca, logo, fotos, videos, reseñas, cifras ni textos literales. En cada hueco va un cartel "FOTO n" del mismo tamaño, y un `QUE-CAMBIAR.md` sección por sección con la captura de la referencia al lado.
- **Packs sin app:** un producto con variantes + un descuento automático por cantidad (uno desde 3, otro desde 5) que no se combinan entre sí. Descuento = precio × cantidad − precio del pack. Si el tema también muestra el precio del pack, hay que cambiar los dos lados.
- **Cómo cobra la referencia:** agregar el pack a su carrito y leer `/cart.js` → `discount_application`. No hace falta llegar a su checkout.
- **Envío:** el checkout usa la tarifa del **mercado**; una tienda nueva puede traer una en otra moneda.
- **Probar el checkout con un script:** ocultar el aviso de cookies y la barra de vista previa, que tapan el botón; y esperar el total final, porque antes aparece el precio tachado y parece que falta el descuento.
- **Nombre de la tienda:** sale en el checkout y en los emails. Nunca el de la marca de referencia.
- **Cosmética y alimentos:** pedir los papeles del país antes de vender; no prometer curas.

## 8. Publicar (solo con OK del usuario)
```bash
shopify theme publish --store DESTINO.myshopify.com --theme ID --force
```
Confirmar con `theme list` (rol `live`) y con `Shopify.theme = {..."role":"main"}` en el HTML. El tema anterior queda guardado para volver atrás.

**Checklist del usuario:** home completa (videos, banners), 2 fichas de producto (metacampos e imágenes de detalle), menú y footer, páginas, políticas y una compra de prueba.

**Conectar un dominio comprado afuera (probado el 2027-01-02 con Hostinger):** la API y la CLI de Shopify **no pueden agregar dominios** (solo leerlos). Orden que funciona:
1. En el proveedor: registro A `@` → `23.227.38.65` y CNAME `www` → `shops.myshopify.com` (Hostinger lo hace solo en DNS → Configuración rápida → Shopify). Borra lo que hubiera en esos dos registros: mirar antes qué hay.
2. En Shopify → Configuración → Dominios → Conectar dominio existente, lo hace el usuario. Puede pedir un TXT `shopify_verification`: cargarlo en el proveedor, comprobarlo con `dig TXT shopify_verification.DOMINIO` y recién ahí tocar "Actualicé los registros DNS". Ojo con la letra O y el cero en las capturas.
3. Comprobar con `{shop{primaryDomain{host} domains{host sslEnabled}}}`. Shopify lo deja como principal enseguida, **aunque el certificado todavía no exista**, y `.myshopify.com` ya redirige ahí: la tienda no abre hasta que sale. `sslEnabled: true` no alcanza como prueba; probar `https://` de verdad. Conviene conectarlo sin anuncios corriendo.
4. Un dominio nuevo no trae email. Si trae SPF `-all` y DMARC `reject`, hay que cambiarlos antes de mandar correos desde él.

**Fuera de alcance (lo revisa el usuario):** nombre de la tienda, dominio, pagos, envíos y zonas, impuestos, Markets, apps y su configuración, notificaciones por email, idiomas, ubicaciones de inventario, clientes y pedidos (no se clonan).

---

## 9. Errores reales y su solución

| Síntoma | Causa | Solución |
|---|---|---|
| `Looks like you don't have access to this dev store` | Sesión del CLI cacheada con otra cuenta | `shopify auth logout` + login con la cuenta dueña |
| Conector MCP de Shopify "invalidated" una y otra vez | El conector pierde la autorización | No depender de él: `shopify store auth/execute` |
| `Setting 'video_full' ... shopify-hosted video` en el push | Videos inexistentes en el destino → `index.json` no se guarda (home 404) | Subir los videos (5.3) y re-push de `templates/index.json` |
| `fileCreate` con URL de video rechazado | Shopify exige subir los bytes del video | `upload_videos.py` (staged upload) |
| Matrixify: `Metafield reference value not found` | Faltan en destino los archivos de metacampos `file_reference` | Subirlos antes (`classify_files` + `upload_images`) y reapuntar IDs (`--map`) |
| Matrixify: `Metafield Definition [...] not found` (colecciones automáticas) | Faltan las definiciones de metacampos | `metafieldDefinitionCreate` con `smartCollectionCondition` (5.2) |
| Matrixify: `URL is not valid ... 502 Bad Gateway` | El CDN de una imagen externa falló → **el producto no se crea** | Crear ese producto con `build_productset.py ... <handle>` + productSet |
| Matrixify: `Location for column "Inventory Available: <dirección>" not found` (falla **todo**) | El archivo trae una ubicación de inventario de otra tienda | Sacar esas columnas o crear la ubicación. O cargar los productos por CLI |
| Matrixify: `Published: Shop / Point of Sale ... channel not found` | El canal no existe en el destino | Solo un aviso: publicar en los canales que existan |
| Matrixify: 100 ítems de menú `Resource Handle ... not found` | Se importaron menús antes que productos y colecciones | Sincronizar menús al final con `sync_menus.py` |
| Precios redondeados (14.95 → 15) | Moneda del destino sin decimales (PYG) | Cambiar la moneda **antes**. Si ya pasó, `build_prices.py` |
| Descuentos "nuevos" activos en el destino (WELCOME15, automático 10%) | Venían en un Matrixify viejo de otra tienda | Compararlos con el origen. Los desactiva el usuario |
| `Automatic management for Privacy Policy must be turned off` | La política de privacidad es automática | El usuario la desactiva y después `shopPolicyUpdate` |
| `store auth` no muestra link / `Timed out waiting for OAuth callback` | Abre el navegador directo / el usuario tardó | `capturar-link-auth.sh`, pasar el link y aprobar rápido |
| `401 Service is not valid for authentication` en `theme ...` | Se re-autorizó `store auth` y se cortó la sesión de temas | `shopify auth logout` + login |
| `ETIMEDOUT` en el CLI | Cortes de red | Reintentos automáticos en los scripts. Verificar duplicados después |
| `store execute` sin salida o colgado | Esperaba stdin | Agregar `< /dev/null` |
| Texto viejo sigue visible después de cambiar un setting | Estaba en un **bloque** y no en la sección | `grep` del texto exacto en los JSON del tema |
| `json.load` falla en `settings_data.json` / `*-group.json` | Comentario `/* */` al inicio | `edit_theme_json.py` |
| Borrar o desactivar descuentos bloqueado por Claude Code | Clasificador de permisos (recurso compartido) | No forzarlo: lo hace el usuario en el admin, o agrega un permiso con `/permissions` |
| Imágenes del tema en 404 | Tampoco existen en el origen | Buscarlas en la tienda madre o pedírselas al usuario |
| Pestaña del navegador dice "My Store" | Nombre de la tienda por defecto | Lo cambia el usuario en Settings → General (no hay API) |
| Una imagen del tema `.avif` aparece en Files del destino como `.png` | Shopify convierte AVIF al crear el archivo | Cambiar la referencia `shopify://shop_images/X.avif` → `X.png` en el JSON del tema del destino |
| Menú: `Couldn't create link "Privacy Policy", shop_policy not found` | La política no existe todavía en el destino | Cargar las políticas antes; `sync_menus.py` reasigna `SHOP_POLICY` por tipo |
| Al elegir un color no cambia la foto | Las variantes se crearon sin `file` | Exportar con `image { url }` en variantes y `build_productset.py` (asigna la foto) |
| curl devuelve "Verifying your connection..." | Anti-bots de Shopify | Comparar desde el navegador integrado (`fetch` + `innerText`) |
| compare.py marca orden distinto en una colección automática | Shopify calcula el orden ("más relevantes") | Ya contemplado: en automáticas no manuales compara solo el conjunto |
| Productos duplicados con handle `-1`, `-11`… | Se reintentó un bulk que dio `ETIMEDOUT` pero ya corría en Shopify | Ver `currentBulkOperation` antes de reintentar. Si ya pasó: listar los que no están en el origen y borrarlos (bulk `productDelete`, con OK) |
| `theme push --json` "sin errores" pero el cambio no aparece | La salida trae `theme.errors` (ej. `name` del schema de una sección con más de 25 caracteres) y ese archivo no se subió | Leer siempre `theme.errors` del JSON; verificar con `theme pull` + `diff -rq` |
| `Access denied for markets field` | Falta `read_markets` en `store auth` | Agregarlo a los permisos desde el principio |
| `shopify theme pull` / `theme push` se queda colgado sin mostrar nada (minutos) | Sesión de temas del CLI trabada | Hacerlo **por API** con `store auth` (`read_themes`/`write_themes`), sin login de temas: `scripts/bajar_tema_api.py` (bajar), `scripts/crear_tema_api.py` (zip → staged upload → `themeCreate` sin publicar), `scripts/subir_archivos_tema.py` (`themeFilesUpsert`). Publicar con `themePublish` (con OK) |
| `themeCreate` da *"Src The file does not exist (404)"* y el POST del zip devuelve 400 | El zip del tema es muy pesado (ej. 90 MB de imágenes en `assets/`) | `scripts/tema_en_partes.py ORIGEN THEME_ORIGEN DESTINO CARPETA "NOMBRE"`: crea el tema con un zip sin los assets pesados y después sube esos assets con `themeFilesUpsert` tipo URL (la URL del CDN del tema del origen). Verificar con `bajar_tema_api.py` + `diff -rq` |
| Todo sale "Sold out" en la tienda nueva aunque el stock no se controla y el admin dice disponible | El mercado no tiene envío propio: `shop.shipsToCountries` vacío y `markets.delivery.shipping` null (la zona del perfil no alcanza) | `marketUpdate` con `delivery.shipping.optionDefinitionsToCreate.flatRate` y en `rateGroups.conditions.originLocationsToAdd` el depósito. Comprobar `shipsToCountries` y un `/products/x.js` con `available: true` |
| El regalo a $0 se ve en el carrito pero no en el checkout externo (Hurry) | Hurry prepara el pedido por adelantado y lo rehace cuando ve un cambio por `window.fetch`. El script de la promo agregaba el regalo con el `fetch` original guardado, Hurry no se enteraba y usaba el pedido viejo. **Hurry sí acepta líneas a precio 0** | Todo cambio del carrito hecho por el tema va con `window.fetch` (no con una copia guardada). Probar un pedido con regalo hasta el checkout, con un carrito nuevo: el mismo carrito reutiliza el pedido anterior |
| `grep`/`diff` sobre la carpeta del cliente se cuelgan minutos sin mostrar nada | iCloud dejó los archivos "solo en la nube" (`find ... -flags +dataless`) y los baja de a uno al leerlos | Trabajar el tema en una copia en el scratchpad (fuera de iCloud), por ejemplo la que baja `bajar_tema_api.py` del tema ya subido, o antes `brctl download` |
| `sync_collections.py` / `compare.py` dan `KeyError: 'handle'` | Una colección tiene un metacampo (ej. `seo.hidden` de una colección oculta) que el export trae como hijo | Ya corregido (se saltean los hijos sin handle). Cargar el metacampo aparte con `metafieldsSet` |
| Productos dan **404 en un país** aunque `/products.json` los lista y `publishedInContext(country)` da `false` | Ese mercado está en **Shopify Managed Markets** (`adaptivePricingEnabled`, DDP; el "Rest of World" suele tener handle `managed-market`): cada producto nuevo pasa por revisión | No se arregla con catálogos de mercado ni web presence (probado). Avisar al usuario: esperar la aprobación o sacar el mercado de Managed Markets en el admin. Revisarlo al empezar (`market { priceInclusions }`) |
| En zsh, `X='shopify store execute ...'; $X -q ...` no hace nada | zsh no separa variables en palabras | Escribir el comando completo |
| Vista previa redirige a `/password` en el navegador integrado | Tienda con contraseña; el navegador integrado no tiene la sesión del admin | El usuario escribe la contraseña en el **panel del navegador de la app** (no en su navegador). Claude no la escribe ni la pide en el chat |
| Capturas del navegador integrado quedan "congeladas" al hacer scroll | Con el panel oculto la página no se repinta | Navegar a `URL#id-de-la-sección` (cada navegación da una captura nueva). En computadora emular ~1100 px de ancho: más ancho se achica y se corta |
| Tema con textos en inglés ("Add to cart") aunque la tienda es de Paraguay | El idioma principal de la tienda es inglés | Por API: `shopLocaleEnable` + publicar + `webPresenceUpdate(defaultLocale:"es")` (ver la fila del idioma del destino). Si no hay permisos: copiar `locales/es.json` sobre `locales/en.default.json` |
| En celular la página se sale de costado | Grillas `1fr 1fr` con textos `nowrap`: la columna no se achica | Usar `minmax(0,1fr)`. Medir con `document.documentElement.scrollWidth` contra `clientWidth` |
| El origen manda el checkout a una plataforma externa (`<script src="https://uruscrm.com/checkout.js?...">` u OPS en `layout/theme.liquid`) | El script es de la cuenta de la tienda de origen | **Preguntar** antes de clonar: si se copia, las ventas del destino van a ese checkout. Por defecto sacar esa línea de `tema-destino/` |
| Pide el link de `store auth` del origen otra vez | Puede seguir vigente la autorización de una sesión anterior | Probar primero `shopify store execute -s ORIGEN -q '{ shop { name } }'`; si responde, no pedir otro link |
| Login del CLI: `request to https://accounts.shopify.com/oauth/token failed ... ETIMEDOUT / socket disconnected` después de aprobar | Corte de red justo al final | Repetir `shopify theme list --store ...` (código nuevo) y pasar el link otra vez |
| Destino con textos del tema y checkout en español ("PAGAR PEDIDO", "Total estimado") y el origen en inglés | Idioma principal del destino en español | **Se hace por API** (permisos `read_locales,write_locales,write_markets`): `shopLocaleEnable(locale:"en", marketWebPresenceIds:[ID])`, `shopLocaleUpdate(locale:"en", shopLocale:{published:true})` y `webPresenceUpdate(id:ID, input:{defaultLocale:"en", alternateLocales:[]})` (ID de `webPresences{nodes{id}}`). Tema, carrito, banner de cookies y checkout pasan a inglés al instante. `shopLocales` sigue marcando el español como `primary` (eso no tiene API), pero el cliente no lo ve |
| El checkout de Hurry sale en español (u otro idioma) aunque la tienda esté en inglés | Hurry usa el idioma del navegador del cliente; `langDefault` y `defaultLang` no lo cambian | Bloque HTML invisible en el diseño del checkout (posición `AFTER_SUBMIT`): `<img src="data:," style="display:none" onerror="...">` que guarda `language=en` en `localStorage` y recarga una sola vez. No usar `<script>`: `</script>` rompe todos los bloques. Los campos de Stripe siguen el idioma del celular |
| Con Hurry, el carrito muestra logos de PayPal o Shop Pay que el checkout no ofrece | Vienen del valor por defecto `payment_icon` del tema | Cambiarlo por los medios reales en `settings_schema.json`, `footer` y `main-product`. Apagar también el campo de código de Hurry si el descuento ya viene del carrito |
| El checkout dice "Esta tienda no puede aceptar pagos en este momento" | El destino no tiene proveedor de pagos | Lo configura el usuario (Settings → Payments) o su checkout externo |
| La tienda nunca puede tener plan pago ni sacar la contraseña (Configuración → Plan dice solo "Custom plan · Tienda en desarrollo") | Es una **tienda de desarrollo**: Shopify no la convierte a producción | Revisar el tipo **antes** de armar nada (`shop{plan{displayName partnerDevelopment}}` y si en Configuración → General aparece la sección **"Transferir tienda"**). Si es "tienda para transferir a cliente", se transfiere y el cliente elige el plan (así el partner cobra 20 % del plan + 0,1 % de las ventas por 4 años). Si es de desarrollo, crear una "Client transfer store" en el Dev Dashboard y recargar con los scripts |
| Después de transferir la tienda al cliente, `store execute` da "No stored app authentication found" | La transferencia borra el acceso de la app del CLI | Pedir un `store auth` nuevo (lo aprueba el colaborador o el dueño) |
| `themeCreate` deja el tema sin `header-group.json` (no hay cabecera) y no avisa | `themeCreate` descarta en silencio los JSON inválidos (ej. `padding_top: 14`, que no es múltiplo de 4) | Después de crear, comparar la lista de archivos del tema con la local y subir los que faltan con `themeFilesUpsert` (`scripts/upsert.py`), que sí muestra el error |
| Nombre de la tienda, zona horaria, métodos de pago manuales, teléfono obligatorio en el checkout | No existen en la Admin API (ni con todos los permisos) | Hacerlo en el panel (o desde el navegador con la sesión del usuario). Configuración de apps como Releasit: solo desde la app |
| Las copias ocultas o de regalo aparecen dentro de las categorías | `productDuplicate` copia también las colecciones manuales del original | Después de duplicar, `collectionRemoveProducts` en esas colecciones, y en el tema filtrar por tag (`hidden-offer`) en colecciones, búsqueda, sugerencias y recomendados |
| Las páginas devuelven 429 `local_rate_limited` al revisar la tienda con `curl` | Shopify frena los pedidos seguidos desde la misma conexión | No insistir: revisar con `fetch` desde el navegador, dentro de la misma tienda, con 1,5 s entre página y página |
| El origen está inhabilitado (HTTP 402) pero hay una copia guardada | El admin y la tienda del origen ya no responden, aunque las fotos del CDN pueden seguir abiertas | Clonar desde los exports guardados y pasar las URL del CDN a `fileCreate` / `productSet` para que Shopify las tome directo. Antes de publicar, preguntar por qué se inhabilitó |
| Ítems del menú quedan como link HTTP | `sync_menus.py` se corrió antes de que terminara `sync_collections.py` | Esperar a que termine y volver a correr el mismo comando |
| `git add/commit` se cuelga en `clientes/` y deja `index.lock` | Disco lleno: iCloud deja los archivos "solo en la nube" apenas se guardan | Clonar el repo fuera de iCloud (`git clone --depth 1 --filter=blob:none --sparse` + `sparse-checkout set <carpeta>`), copiar ahí y hacer push. Avisar al usuario que libere espacio |

---

## 10. Historial de aprendizajes

- **v2:** dependía del conector MCP (se invalidaba) y los videos se subían a mano.
- **v3 (primer clon):** todo por CLI, chequeo de moneda, definiciones de metacampos antes de las colecciones, comparar antes de crear y re-sincronizar precios.
- **v4 (segundo clon):**
  - Videos subidos por CLI (staged upload).
  - Clasificación de Files: las fotos de producto no se suben aparte.
  - **Reapuntar metacampos `file_reference`** con un mapa de IDs.
  - Sincronización de colecciones (productos y orden) y de menús (resourceId por handle).
  - Verificar el origen y la fecha de los archivos locales del usuario.
  - Una diferencia no siempre es una edición intencional.
  - Fase de **adaptación a la marca**: políticas desde PDF, páginas, footer, ficha de producto, logo y favicon, nombre del tema.
  - Política de privacidad automática.
  - Link de `store auth` capturado con un wrapper.
  - Pedir todos los permisos (incluidos descuentos) de una vez.
- **v4.1 (tercer clon, clon idéntico):**
  - Foto por variante y stock por ubicación (`build_productset.py --location`); `compare.py` ahora revisa también fotos de variantes, stock, vendor, tipo, etiquetas y descripción.
  - `sync_menus.py` reasigna ítems de políticas (`SHOP_POLICY`).
  - AVIF → PNG en Files; app embeds descartados hasta instalar las apps.
  - Comparar el texto visible con la vista previa (cookies) y revisar mercados.
  - Permisos `read_locations` y `read_markets`.
- **v4.6 (sexto clon, con ofertas y checkout externo):** checkout externo del origen se saca del clon (preguntar), reutilizar `store auth` vigente, reintentar login del CLI ante cortes de red, ofertas con copias `-offer` viajan solas (el snippet usa handles), reemplazos de datos legales con un script por cliente, idioma principal y pagos del destino.
- **v4.9 (réplica sin acceso, producto físico):** packs con descuentos automáticos, carteles "FOTO n", `QUE-CAMBIAR.md` y prueba de checkout por script (§7.v).
- **v4.8 (clon con dos mercados):** formularios heredados pasados al contacto nativo de Shopify (§7.w) y **botón flotante** de regalo que reabre el pop-up, con monto y moneda por país, escondido con el menú o los filtros abiertos.
- **v4.7 (tienda armada desde una copia guardada):** clon desde el respaldo con el origen inhabilitado, copias ocultas sacadas de las colecciones heredadas, revisión sin chocar con el límite 429, menús después de las colecciones, botón flotante abajo en computadora para no tapar el banner.
- **v4.5 (tienda desde cero, sin origen):** análisis de referencias no Shopify + Instagram, tema Dawn limpio con secciones propias, fotos de ejemplo con Nano Banana subidas a Files y reutilizadas en `productSet` con `files: [{id}]`, colecciones automáticas por etiqueta, revisión con contraseña e idioma principal en inglés.
- **v4.4 (repetición del quinto clon):** `bulk_mutation.py` (2.646 productos al primer intento, sin duplicados). Un clon repetido del mismo origen reutiliza `tema-destino/` y los scripts; solo hace falta autorizar el destino.
- **v4.3 (quinto clon, 2.646 productos y 168 colecciones automáticas):** no reintentar bulks con `ETIMEDOUT` sin mirar `currentBulkOperation`; `sync_collections.py` crea automáticas; `sync_discounts.py` + `q_discounts.graphql`; moneda distinta a pedido del usuario (mismo número, sin convertir) y ajustes de montos en el tema.
- **v4.2 (cuarto clon, 1.163 productos):** colecciones automáticas comparadas sin orden, consultas de canales (`q_pubs` / `q_colpubs`), comparación visible por navegador cuando hay anti-bots, "Taxes included".
  - `< /dev/null` en los comandos del CLI.

---

## Casos (resumidos, sin datos de los negocios)

### Caso 1: tienda de cartas coleccionables
- Unos 490 productos con 1.500 variantes, 670 metacampos de texto y fecha, 175 colecciones (4 automáticas por metacampo), 10 páginas y 4 menús. Sin videos.
- **Problemas:**
  - El destino ya tenía casi todo cargado por Matrixify.
  - El destino estaba en **PYG**: Shopify redondeó unos 1.500 precios.
  - 1 producto falló por una imagen 502.
  - 3 colecciones automáticas no se crearon porque faltaban las definiciones de metacampos.
- Se resolvió todo por CLI, la comparación final dio 0 diferencias y se publicó.

### Caso 2: tienda de cosmética coreana (con cambio de marca)
- Unos 140 productos con 220 variantes, 1.600 fotos, 430 metacampos (114 `list.file_reference` → 432 imágenes de detalle y "cómo usar"), 70 colecciones manuales, 6 páginas, 7 menús, 60 videos y 37 imágenes en el tema.
- **Problemas:**
  - Los archivos locales que dio el usuario eran de **otra tienda** y estaban viejos.
  - Ese Matrixify viejo se importó en el destino: fallaron todos los productos (ubicación de inventario) y quedaron 3 descuentos y páginas de la marca vieja.
  - 9 imágenes del tema no existían ni en el origen (7 se recuperaron de la tienda madre).
  - Hubo que adaptar todo a la marca nueva: 6 políticas desde un PDF, páginas, footer, ficha de producto, logo y favicon (SVG → PNG), una página de reclamos con su menú en el footer y el nombre del tema.
- **Pendientes del usuario:** desactivar descuentos viejos y cambiar el nombre de la tienda.

---

### Caso 3: tienda de calzado (clon idéntico)
- Origen en GBP → destino recién creado en otra moneda (se cambió a GBP antes de cargar productos).
- 2 productos (uno con 6 colores × 9 talles, una foto por color y stock por variante), 1 colección, 2 páginas, 2 menús, 6 políticas, ~180 imágenes. Sin metacampos ni videos. Dos apps con app embeds en el tema.
- **Problemas:** faltaba la foto de cada variante en la consulta, una imagen AVIF quedó como PNG, el footer falló por el ítem de la política de privacidad y faltaba el permiso `read_markets`.
- La comparación dio NINGUNA en la primera pasada. Quedó para el usuario: nombre de la tienda, mercados, instalar las apps y publicar.

### Caso 4: tienda grande de cartas coleccionables (clon idéntico)
- Origen y destino en GBP; destino vacío. ~1.150 productos, ~3.700 variantes, ~2.200 fotos, 2 definiciones de metacampos, 70 colecciones (1 automática), 7 páginas, 9 menús. Sin apps ni videos.
- productSet en bulk sin errores en una pasada. La sincronización de colecciones tarda más de 10 minutos: correrla en segundo plano.
- La comparación dio NINGUNA tras contemplar el orden de las colecciones automáticas. Quedó para el usuario: nombre, mercados, impuestos incluidos y publicar.

### Caso 5: tienda grande de coleccionables con moneda distinta (clon idéntico)
- Origen en EUR → destino en GBP; el usuario pidió **el mismo número** de precio sin convertir. ~2.600 productos, ~8.000 fotos, ~170 colecciones casi todas automáticas por etiqueta, 12 páginas, 5 descuentos.
- Montos en EUR dentro del tema (meta de la barra del carrito y un texto con €): se ajustaron a GBP.
- La red cortaba seguido: reintentar una carga masiva que en realidad seguía corriendo duplicó ~1.400 productos (se borraron con OK). Regla nueva: revisar `currentBulkOperation` antes de reintentar.

### Caso 6: clon de una tienda con ofertas y checkout externo, a otra LLC
- Origen y destino en GBP; destino vacío. ~150 productos (incluidas las copias ocultas `-offer` de las ofertas), ~470 imágenes y 60 videos, 70 colecciones, 6 páginas, 7 menús, 1 descuento activo.
- Misma marca, otra empresa legal: un script de reemplazos cambió empresa, dirección, teléfono y email en footer, ficha de producto, páginas y políticas.
- El origen cargaba un checkout externo en `theme.liquid`: se sacó del clon a pedido del usuario. Las ofertas siguieron andando porque usan handles.
- La comparación dio NINGUNA (el título de la colección `frontpage` venía en el idioma del destino). Publicado con OK y probado hasta el checkout. Pendientes del usuario: pagos e idioma principal.

### Caso 7: tienda nueva de perfumes y decants (Sudamérica), sin acceso a las referencias
- Referencias que eran Shopify: se leyó su `/products.json` público (precios, variantes 3/5/10 ml, combos). Otra en WooCommerce: `/wp-json/wc/store/v1/products?search=`.
- Catálogo del cliente desde fotos de Drive; combos de 4 decants con 15 % menos y precio tachado; colecciones automáticas por etiqueta; políticas según la ley local; idioma por API.
- Tema Dawn limpio subido con `themeCreate` (zip por `stagedUploadsCreate`) y retocado con `themeFilesUpsert` (`scripts/upsert.py`): no hace falta login del CLI de temas. Ojo: `themeCreate` descarta en silencio los JSON inválidos.
- La tienda era "para transferir a cliente": se transfirió al dueño, que eligió el plan. El partner cobra comisión solo si el cliente activa el plan por la transferencia.
- Pedidos por formulario (app Releasit COD) con redirección a WhatsApp; se sacó el carrito para que la compra sea directa desde la ficha.

## Estructura del repo
```
README.md                     este manual
plantilla-datos-tienda.md     ficha para completar con los datos de cada clon
queries/                      consultas GraphQL (bulk y normales)
scripts/
  xlsx2json.py                leer el Import Result de Matrixify (sin dependencias)
  classify_files.py           qué archivos de Files subir (y cuáles no)
  upload_images.py            subir imágenes por URL (fileCreate) + mapa de IDs
  upload_videos.py            subir videos o imágenes locales (staged upload)
  build_productset.py         productos del origen → productSet (con --map para file_reference)
  sync_collections.py         colecciones: crear faltantes (manuales y automáticas) y dejar los mismos productos en el mismo orden
  sync_discounts.py           descuentos Basic (automáticos y por código) del origen al destino
  bulk_mutation.py            bulk con mutaciones seguro ante ETIMEDOUT (no duplica)
  sync_menus.py               menús con resourceId reasignado por handle
  build_prices.py             corregir precios que difieren
  compare.py                  comparación completa origen vs destino (objetivo: NINGUNA)
  edit_theme_json.py          editar JSON del tema preservando el comentario de Shopify
  capturar-link-auth.sh       obtener el link de `shopify store auth`
  analizar_referencia.py      (modo B) analizar una tienda sin acceso: tema, secciones, colores, productos
  generar_imagenes.py         (modo B) portadas, hero y logos con Nano Banana (API de Gemini)
  armar_productos.py          (modo B) validar los 6 ebooks de marca.json y armar el JSONL de productSet
  armar_tema.py               (modo B) copiar las secciones eb-* al tema y escribir sus JSON
  generar_politicas.py        (modo B) completar las 5 políticas con los datos de la LLC
modo-b/                       manual del modo B + ficha, estilo por defecto, prompts de imágenes y plantillas
```
