# Embed Web Chat Widget (`web_widget`)

Embed the Iris `web_widget` channel on any website or web application.

## Steps

1. Go to **Settings -> Channels -> Web Widget** and create a widget key.
2. Add your allowed origins (e.g., `https://app.example.com`) to enforce CORS and origin checks.
3. Paste the embed snippet before `</body>`:

```html
<script
  src="https://cdn.example.com/iris-widget.js"
  data-widget-key="wk_live_..."
  data-locale="th"
  async
></script>
```

4. See `examples/ext2/11_web_widget_embed/embed.html` for a complete runnable example.
