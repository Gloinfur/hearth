<script>
  /** Icon aus dem Sprite (Icons.svelte). name ohne Präfix, z. B. "broom". */
  let { name, klasse = '' } = $props();
</script>

<svg class="ws-icon {klasse}" aria-hidden="true"><use href="#i-{name}" /></svg>
