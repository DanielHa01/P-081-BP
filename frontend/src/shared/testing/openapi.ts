import Ajv2020 from 'ajv/dist/2020';
import addFormats from 'ajv-formats';
import { expect } from 'vitest';
import openapi from '../../../../docs/contracts/reference/openapi.json';

const ajv = new Ajv2020({ strict: false, allErrors: true });
addFormats(ajv);
ajv.addSchema({ $id: 'urn:gsm08:contract', components: openapi.components });

export function expectSchema(schema: string, data: unknown): void {
  const check = ajv.compile({ $ref: `urn:gsm08:contract#/components/schemas/${schema}` });
  expect(check(data), JSON.stringify(check.errors)).toBe(true);
}
