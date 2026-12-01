import { pluginQRCode } from '@lynx-js/qrcode-rsbuild-plugin';
import { pluginReactLynx } from '@lynx-js/react-rsbuild-plugin';
import { defineConfig } from '@lynx-js/rspeedy';
import { pluginTypeCheck } from '@rsbuild/plugin-type-check';

export default defineConfig({
  source: {
    define: {
      __API_URL__: JSON.stringify(process.env.MOVEOUT_API_URL ?? ''),
      __API_TOKEN__: JSON.stringify(process.env.MOVEOUT_API_TOKEN ?? ''),
    },
  },
  plugins: [pluginQRCode(), pluginReactLynx(), pluginTypeCheck()],
});
