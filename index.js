/**
 * dsh-plugin-release — Bundle Doctor.
 *
 * One tool, `bundle_doctor`, that checks a local DSH plugin package before it is
 * published: manifest, cordis patch, exports/files, icon, locale, detail,
 * optional GitHub repo metadata, and the awesome-dsh-plugin YAML entry.
 */
import { execFile } from 'node:child_process'
import { promisify } from 'node:util'
import { existsSync } from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const execFileAsync = promisify(execFile)
const HERE = path.dirname(fileURLToPath(import.meta.url))
const SCRIPT = path.join(HERE, 'vendor', 'bundle_doctor.py')

export const name = 'plugin-release'
export const inject = ['tools']

function pythonCandidates() {
  const bundled = process.env.USERPROFILE
    ? path.join(process.env.USERPROFILE, '.dsh', 'dsh-runtimes', 'dsh-primary-runtime', 'dependencies', 'python', 'python.exe')
    : undefined
  return [process.env.DOCTOR_PYTHON, bundled, 'python', 'python3']
    .filter(Boolean)
    .filter((c, i, all) => all.indexOf(c) === i)
    .filter((c) => !path.isAbsolute(c) || existsSync(c))
}

let cachedPython

async function runWith(command, args, signal) {
  try {
    const { stdout, stderr } = await execFileAsync(command, [SCRIPT, ...args], {
      timeout: 60000,
      windowsHide: true,
      maxBuffer: 4 * 1024 * 1024,
      encoding: 'utf8',
      signal,
    })
    return (stdout || stderr || '').trim()
  } catch (error) {
    const detail = [error?.stdout, error?.stderr].filter(Boolean).join('\n').trim()
    const wrapped = new Error(detail || error?.message || 'bundle_doctor failed')
    wrapped.code = error?.code
    throw wrapped
  }
}

async function runDoctor(args, signal) {
  const candidates = cachedPython ? [cachedPython] : pythonCandidates()
  let last
  for (const c of candidates) {
    try {
      const text = await runWith(c, args, signal)
      cachedPython = c
      return text
    } catch (error) {
      last = error
      if (error?.code === 'ENOENT' || error?.code === 'EACCES' || c === 'python' || c === 'python3') continue
      throw error
    }
  }
  throw last ?? new Error('no Python interpreter found; set DOCTOR_PYTHON')
}

const tool = {
  name: 'bundle_doctor',
  description:
    'Preflight a local DSH plugin bundle before publishing. Checks package.json dsh.bundle.patch, cordis.patch.yml, exports/files, icon format/size, locale meta and detail, README, and optionally the public GitHub repo (topics, age, visibility). Generates the awesome-dsh-plugin YAML entry. Local files first; only the repo check uses the network.',
  parameters: {
    type: 'object',
    additionalProperties: false,
    required: ['path'],
    properties: {
      path: { type: 'string', description: 'Absolute path to the plugin package directory (the one containing package.json).' },
      repo: { type: 'string', description: 'Optional GitHub repo, owner/name or https://github.com/owner/name, for topic/age/visibility checks and YAML generation.' },
      category: {
        type: 'string',
        description: 'awesome-dsh-plugin category for the generated YAML. Default tools.',
      },
      json: { type: 'boolean', description: 'Return the full report as JSON.' },
    },
  },
  output: {
    schema: { type: 'string' },
    render(_args, value) {
      return [{ type: 'text', text: String(value) }]
    },
  },
  async execute(args, exec) {
    const cli = ['--path', path.resolve(args.path)]
    if (args.repo) cli.push('--repo', args.repo)
    if (args.category) cli.push('--category', args.category)
    if (args.json === true) cli.push('--json')
    return runDoctor(cli, exec.signal)
  },
}

export function apply(ctx) {
  ctx.effect(() => ctx.tools.register(tool))
}
