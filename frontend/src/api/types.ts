export interface RegionNode { id: string; parent_id: string | null; level: string; code: string; name: string; active: boolean; children: RegionNode[] }
export interface RegionRow extends RegionNode { depth: number }
export function flattenRegions(nodes: RegionNode[], depth = 0): RegionRow[] {
  return nodes.flatMap((node) => [{ ...node, depth }, ...flattenRegions(node.children || [], depth + 1)])
}
export interface Page<T> { items: T[]; total: number; page: number; page_size: number }
export interface UserRow { id: string; email: string; display_name: string; active: boolean }
export interface RoleRow { code: string; name: string; scope_level: string | null; permissions: string[] }
export interface AssignmentRow { id: string; role_code: string; region_id: string | null; active: boolean }
export const levelNames: Record<string, string> = { CITY: 'Kota', DISTRICT: 'Kecamatan', VILLAGE: 'Kelurahan', RW: 'RW', RT: 'RT' }
