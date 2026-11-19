// ESLint 9 "flat config": one array of rule sets, applied in order.
import js from '@eslint/js';
import prettier from 'eslint-config-prettier';
import reactHooks from 'eslint-plugin-react-hooks';
import reactRefresh from 'eslint-plugin-react-refresh';
import globals from 'globals';
import tseslint from 'typescript-eslint';

export default tseslint.config(
  { ignores: ['dist', 'node_modules'] },
  {
    files: ['**/*.{ts,tsx}'],
    extends: [js.configs.recommended, ...tseslint.configs.recommended],
    languageOptions: { ecmaVersion: 2022, globals: globals.browser },
    plugins: { 'react-hooks': reactHooks, 'react-refresh': reactRefresh },
    rules: {
      // Rules of Hooks (hooks only at top level) + complete useEffect dependency lists
      ...reactHooks.configs.recommended.rules,
      // Hot reloading only works when a file exports components only
      'react-refresh/only-export-components': ['warn', { allowConstantExport: true }],
    },
  },
  prettier, // last: turns off style rules that Prettier handles
);
