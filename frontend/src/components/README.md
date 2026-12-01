# Componentes comunes

Piezas reutilizables de la interfaz. Antes de armar algo nuevo en una pantalla, revisa esta lista.

| Componente | Para qué |
|---|---|
| `Screen`, `Body`, `Footer` | Estructura de una pantalla: contenido con desplazamiento y botones abajo |
| `Header` | Título, subtítulo, botón volver e ícono opcional |
| `ScreenIntro` | Encabezado sin botón volver |
| `SectionTitle` | Título de una sección |
| `AppText` | Todo el texto; se elige con `variant` |
| `Button` | Botón `primary` o `secondary` |
| `IconButton` | Botón redondo con un ícono |
| `Chip` | Opción que se puede seleccionar |
| `InfoTag` | Dato que se muestra pero no se toca |
| `Badge` | Etiqueta pequeña: `outline`, `purple` o `solid` |
| `Card` | Caja con borde |
| `ToggleCard` | Caja con textos e interruptor |
| `Callout` | Aviso `info` o `warning` |
| `Stepper` | Número con botones − y + |
| `Toggle` | Interruptor |
| `ProgressBar` | Avance entre 0 y 1 |
| `StatusMessage` | Mensaje dentro de una pantalla |
| `LoadStatusScreen` | Pantalla completa mientras carga o si falla |
| `Icon` | Ícono de `icons.ts` |
| `TabBar` | Barra de navegación inferior |

```tsx
<Screen>
  <Header title="Ejercicios excluidos" onBack={back} />
  <Body>
    <Callout title="Espacio necesario" text="Dos metros libres" />
  </Body>
  <Footer>
    <Button label="Guardar cambios" onTap={save} />
  </Footer>
</Screen>
```

## Estilos

- Colores, espacios, radios, bordes y tamaños salen de `theme/tokens.ts`.
- Los textos usan las variantes de `theme/typography.ts`.
- Los estilos fijos van con nombre al inicio del archivo. En línea queda solo lo que cambia con el estado.
- Las medidas propias de un solo dibujo se quedan en su archivo.

## Lynx no es la web

- Para ocupar el espacio libre usa `...fill` (`theme/layout.ts`), no `flex: 1`.
- Los tamaños y radios llevan unidad: `'12px'`, no `12`.
- Estos errores no aparecen al compilar: revisa la pantalla en el teléfono.
