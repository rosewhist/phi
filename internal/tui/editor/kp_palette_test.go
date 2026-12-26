package editor

import (
	"testing"

	"github.com/pulseaiclub/xui"
	"github.com/stretchr/testify/assert"
	"github.com/stretchr/testify/require"

	"github.com/pulseaiclub/phi/internal/components"
	"github.com/pulseaiclub/phi/internal/components/palette"
)

// /kp has to be reachable from the menus the shell actually shows: the `/`
// slash picker and the Ctrl+K palette. The commands package covers the registry
// entries; this walks the editor wiring end to end so a registry that is built
// but never handed to the composer would fail here.
func TestKpPipelineIsInTheMenus(t *testing.T) {
	e := newTestEditor(t)

	// The slash menu is the composer's `/` picker, fed from the same registry.
	var slashItems []string
	for _, item := range e.commands.FilterSlash("kp") {
		slashItems = append(slashItems, item.Path)
	}
	assert.Equal(t, []string{"kp"}, slashItems, "/kp must be in the slash menu")

	// Ctrl+K opens the palette overlay; the kp-pipeline row is on its root page.
	e.composer.Handle(&components.EventContext{},
		xui.KeyEvent{Press: true, Code: xui.KeyRune, Rune: 'k', Mods: xui.ModCtrl})
	require.True(t, e.composer.PaletteOpen())

	root := e.Draw(components.DrawContext{Max: components.Size{Width: 100, Height: 30}, Method: xui.WidthUnicode})
	var overlay *components.Surface
	for i := range root.Children {
		if _, ok := root.Children[i].Surface.Widget.(*palette.CommandPalette); ok {
			overlay = &root.Children[i].Surface
		}
	}
	require.NotNil(t, overlay, "the palette overlay draws")
	text := components.SurfaceText(overlay.Children[0].Surface)
	assert.Contains(t, text, "kp-pipeline", "the kp-pipeline palette row must be visible")
}
