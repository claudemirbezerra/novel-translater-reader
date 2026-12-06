import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import AppMenu from '../src/components/AppMenu'

describe('AppMenu', () => {
  it('has exactly two destinations and marks the current one', () => {
    render(<AppMenu current="discover" onNavigate={() => {}} />)

    const items = screen.getAllByRole('button')
    expect(items.map((b) => b.textContent)).toEqual(['Descobrir novel', 'Capítulos'])
    expect(screen.getByRole('button', { name: 'Descobrir novel' })).toHaveAttribute(
      'aria-current',
      'page',
    )
    expect(screen.getByRole('button', { name: 'Capítulos' })).not.toHaveAttribute('aria-current')
  })

  it('navigates to the chosen destination', async () => {
    const onNavigate = vi.fn()
    render(<AppMenu current="discover" onNavigate={onNavigate} />)

    await userEvent.click(screen.getByRole('button', { name: 'Capítulos' }))

    expect(onNavigate).toHaveBeenCalledWith('chapters')
  })
})
