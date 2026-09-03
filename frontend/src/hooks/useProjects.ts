import { useQuery } from '@tanstack/react-query'
import { fetchProject, fetchProjects } from '@/lib/api'
import type { ProjectFilters } from '@/types'

export function useProjects(filters: ProjectFilters) {
  return useQuery({
    queryKey: ['projects', filters],
    queryFn: () => fetchProjects(filters),
    placeholderData: prev => prev,
  })
}

export function useProject(id: number | undefined) {
  return useQuery({
    queryKey: ['project', id],
    queryFn: () => fetchProject(id!),
    enabled: id != null,
  })
}
