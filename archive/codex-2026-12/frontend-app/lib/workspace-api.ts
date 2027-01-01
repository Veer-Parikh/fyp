export class WorkspaceError extends Error {
  constructor(message: string, readonly status: number) {
    super(message)
  }
}

export async function workspaceApi<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`/api/workspace/${path}`, options)
  const data = await response.json()
  if (!response.ok) {
    throw new WorkspaceError(typeof data.detail === "string" ? data.detail : "Request failed.", response.status)
  }
  return data
}
