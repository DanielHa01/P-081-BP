import path from 'node:path';
import { fileURLToPath } from 'node:url';
import js from '@eslint/js';
import globals from 'globals';
import hooks from 'eslint-plugin-react-hooks';
import tseslint from 'typescript-eslint';

const srcRoot = fileURLToPath(new URL('./src', import.meta.url));
const relative = (filename) => path.relative(srcRoot, filename).replaceAll('\\', '/');
const boundaries = {
  meta: {
    type: 'problem', schema: [],
    messages: { violation: '{{message}}' },
  },
  create(context) {
    const from = relative(context.filename);
    function inspect(node, source) {
      if (typeof source !== 'string') return;
      let to;
      if (source.startsWith('@/')) to = source.slice(2);
      else if (source.startsWith('.')) to = relative(path.resolve(path.dirname(context.filename), source));
      else return;
      const originModule = /^modules\/([^/]+)/.exec(from)?.[1];
      const targetModule = /^modules\/([^/]+)(.*)$/.exec(to);
      let message;
      if (from.startsWith('shared/') && /^(app|pages|modules)\//.test(to))
        message = 'shared không được phụ thuộc app/pages/modules.';
      else if (from.startsWith('pages/') && to.startsWith('app/'))
        message = 'pages không được import ngược app; phối hợp module tại pages.';
      else if (originModule && /^(app|pages)\//.test(to))
        message = 'Module không được phụ thuộc tầng app/pages.';
      else if (originModule && targetModule && originModule !== targetModule[1])
        message = 'Không import module ngang hàng; ghép chúng tại pages/app.';
      else if (targetModule && originModule !== targetModule[1] &&
        targetModule[2] !== '' && !/^\/index(?:\.tsx?)?$/.test(targetModule[2]))
        message = 'Import module qua public index.ts; không import file nội bộ.';
      if (message) context.report({ node, messageId: 'violation', data: { message } });
    }
    return {
      ImportDeclaration(node) { inspect(node, node.source.value); },
      ExportNamedDeclaration(node) { inspect(node, node.source?.value); },
      ExportAllDeclaration(node) { inspect(node, node.source.value); },
      ImportExpression(node) { inspect(node, node.source.value); },
    };
  },
};

export default tseslint.config(
  { ignores: ['dist/**', 'node_modules/**', 'coverage/**', 'playwright-report/**', 'test-results/**'] },
  js.configs.recommended,
  ...tseslint.configs.recommended,
  { languageOptions: { globals: { ...globals.browser, ...globals.node } } },
  {
    files: ['src/**/*.{ts,tsx}'],
    plugins: { 'react-hooks': hooks, architecture: { rules: { boundaries } } },
    rules: {
      'architecture/boundaries': 'error',
      'react-hooks/rules-of-hooks': 'error',
      'react-hooks/exhaustive-deps': 'error',
    },
  },
);
