import Ajv2020 from 'ajv/dist/2020';
import addFormats from 'ajv-formats';
import openapi from '../../../../docs/contracts/reference/openapi.json';
import { ApiError } from './errors';

const ajv = new Ajv2020({ strict: false, allErrors: false });
addFormats(ajv);
ajv.addSchema({ $id: 'urn:gsm08:contract', components: openapi.components });

/** Reject network data that does not match the canonical contract before use. */
export function validateContractData(schema: string, value: Record<string, unknown>): Record<string, unknown> {
  const ref = `urn:gsm08:contract#/components/schemas/${schema}`;
  const validate = ajv.getSchema(ref) ?? ajv.compile({ $ref: ref });
  if (!validate(value)) throw new ApiError('Dữ liệu trả về không đúng hợp đồng API.');
  return value;
}
