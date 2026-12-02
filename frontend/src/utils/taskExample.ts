// Un exemple de requête pour lancer une tâche, construit à partir de ses JSON Schemas.

type Schema = { [key: string]: unknown } | null | undefined;

/** Une valeur plausible pour un JSON Schema : `example`, `default`, `enum`, sinon selon le type. */
export function exampleFromSchema(schema: Schema, depth = 0): unknown {
  if (!schema || depth > 4) return null;
  if (Array.isArray(schema.examples) && schema.examples.length)
    return schema.examples[0];
  if ("default" in schema) return schema.default;
  if ("const" in schema) return schema.const;
  if (Array.isArray(schema.enum) && schema.enum.length) return schema.enum[0];
  const type = Array.isArray(schema.type) ? schema.type[0] : schema.type;
  switch (type) {
    case "object": {
      const properties = (schema.properties ?? {}) as Record<string, Schema>;
      const required = Array.isArray(schema.required)
        ? (schema.required as string[])
        : null;
      // Les propriétés obligatoires d'abord ; s'il n'y en a pas de déclarées, toutes.
      const names = Object.keys(properties).filter(
        (name) => !required || required.includes(name),
      );
      return Object.fromEntries(
        names.map((n) => [n, exampleFromSchema(properties[n], depth + 1)]),
      );
    }
    case "array":
      return [exampleFromSchema(schema.items as Schema, depth + 1)];
    case "string":
      return "string";
    case "integer":
    case "number":
      return typeof schema.minimum === "number" ? schema.minimum : 0;
    case "boolean":
      return false;
    default:
      return null;
  }
}

/** La commande curl qui lance la tâche avec une clé d'API client (`mbc_…`). */
export function taskCurl(
  origin: string,
  serviceId: string,
  taskName: string,
  input: Schema,
  params: Schema,
): string {
  const body = JSON.stringify(
    {
      input: exampleFromSchema(input) ?? {},
      params: exampleFromSchema(params) ?? {},
    },
    null,
    2,
  );
  return [
    `curl -X POST '${origin}/api/services/${serviceId}/tasks/${taskName}' \\`,
    `  -H 'X-API-Key: mbc_VOTRE_CLE' \\`,
    `  -H 'Content-Type: application/json' \\`,
    `  -d '${body}'`,
  ].join("\n");
}
