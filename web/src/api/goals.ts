// Goals: weekly and monthly targets, with how each is going.
import { useMutation, useQuery } from '@tanstack/react-query'
import { json, request, useInvalidate, type Schemas } from './client'

export type Goals = Schemas['Goals']
export type Goal = Schemas['GoalOut']
export type GoalPeriod = Goal['period']
export type GoalMeasure = Goal['measure']

export function useGoals() {
  return useQuery({ queryKey: ['goals'], queryFn: () => request<Goals>('/api/goals') })
}

export function useSetGoal() {
  const invalidate = useInvalidate()
  return useMutation({
    mutationFn: (goal: { period: GoalPeriod; measure: GoalMeasure; target: number }) =>
      request<Goals>(
        `/api/goals/${goal.period}/${goal.measure}`,
        json('PUT', { target: goal.target }),
      ),
    onSuccess: () => invalidate('goals'),
  })
}

export function useRemoveGoal() {
  const invalidate = useInvalidate()
  return useMutation({
    mutationFn: (goal: { period: GoalPeriod; measure: GoalMeasure }) =>
      request<void>(`/api/goals/${goal.period}/${goal.measure}`, { method: 'DELETE' }),
    onSuccess: () => invalidate('goals'),
  })
}
