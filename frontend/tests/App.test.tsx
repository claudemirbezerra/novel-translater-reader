import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import App from '../src/App'

describe('App shell', () => {
  it('renders the title, the menu, and Descobrir novel first', () => {
    render(<App />)

    expect(screen.getByRole('heading', { level: 1, name: 'Leitor de novels' })).toBeInTheDocument()
    expect(screen.getByRole('navigation')).toBeInTheDocument()
    expect(screen.getByLabelText('Título da novel')).toBeInTheDocument()
  })

  it('switches between the two menu destinations', async () => {
    const user = userEvent.setup()
    render(<App />)

    await user.click(screen.getByRole('button', { name: 'Capítulos' }))
    expect(screen.getByRole('heading', { level: 2, name: 'Capítulos' })).toBeInTheDocument()
    expect(screen.queryByLabelText('Título da novel')).not.toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Descobrir novel' }))
    expect(screen.getByLabelText('Título da novel')).toBeInTheDocument()
  })
})
