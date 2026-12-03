import { execFileSync } from 'node:child_process';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const currentDirectory = path.dirname(fileURLToPath(import.meta.url));
const repositoryRoot = path.resolve(currentDirectory, '../..');
const backendUrl = process.env.E2E_BACKEND_URL ?? 'http://localhost:8000';
const adminUrl = process.env.E2E_ADMIN_URL ?? 'http://localhost:5173';
const customerUrl = process.env.E2E_CUSTOMER_URL ?? 'http://localhost:5174';
const posUrl = process.env.E2E_POS_URL ?? 'http://localhost:5176';
const password = process.env.E2E_PASSWORD ?? 'RoyalMarket-E2E#2026';

export default async function globalSetup(): Promise<void> {
  await Promise.all([
    waitForUrl(`${backendUrl}/health/ready/`, 'Backend'),
    waitForUrl(adminUrl, 'Admin frontend'),
    waitForUrl(customerUrl, 'Customer frontend'),
    waitForUrl(posUrl, 'POS frontend'),
  ]);

  try {
    execFileSync(
      'docker',
      [
        'compose',
        '-f',
        'compose.yaml',
        '-f',
        'compose.dev.yaml',
        'exec',
        '-T',
        'backend',
        'uv',
        'run',
        '--frozen',
        'python',
        'manage.py',
        'seed_e2e',
        '--organization-slug=royal-market',
        `--password=${password}`,
      ],
      {
        cwd: repositoryRoot,
        env: process.env,
        stdio: 'inherit',
      },
    );
    execFileSync(
      'docker',
      [
        'compose',
        '-f',
        'compose.yaml',
        '-f',
        'compose.dev.yaml',
        'exec',
        '-T',
        'backend',
        'uv',
        'run',
        '--frozen',
        'python',
        'manage.py',
        'seed_audit',
        '--organization-slug=royal-market',
      ],
      {
        cwd: repositoryRoot,
        env: process.env,
        stdio: 'inherit',
      },
    );
  } catch (error) {
    throw new Error(
      'Unable to prepare E2E data. Start the development stack with Docker Compose Watch, ' +
        'then retry npm run test:e2e.',
      { cause: error },
    );
  }
}

async function waitForUrl(url: string, serviceName: string): Promise<void> {
  const deadline = Date.now() + 30_000;
  let lastError: unknown;
  while (Date.now() < deadline) {
    try {
      const response = await fetch(url);
      if (response.ok) return;
      lastError = new Error(`${serviceName} returned HTTP ${response.status}.`);
    } catch (error) {
      lastError = error;
    }
    await new Promise((resolve) => setTimeout(resolve, 750));
  }
  throw new Error(
    `${serviceName} is not ready at ${url}. Run Docker Compose with --watch before E2E tests.`,
    { cause: lastError },
  );
}
