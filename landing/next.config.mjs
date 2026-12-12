import path from "node:path";
import { fileURLToPath } from "node:url";

const devOrigin = process.env.NEXT_ALLOWED_DEV_ORIGIN?.trim();

export default {
  allowedDevOrigins: devOrigin ? [devOrigin] : [],
  turbopack: { root: path.dirname(fileURLToPath(import.meta.url)) },
};
