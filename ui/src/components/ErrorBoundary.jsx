import React from 'react'

class ErrorBoundary extends React.Component {
  state = { error: null }

  static getDerivedStateFromError(error) {
    return { error }
  }

  componentDidCatch(error, info) {
    console.error('RupeePulse page render failed:', error, info)
  }

  render() {
    if (!this.state.error) return this.props.children

    return (
      <main className="flex min-h-screen items-center justify-center bg-[#080d14] px-4 pt-24 text-white">
        <section role="alert" className="w-full max-w-lg rounded-xl border border-red-800 bg-[#0d141d] p-6 text-center">
          <h1 className="text-xl font-semibold text-red-300">This page could not be displayed</h1>
          <p className="mt-3 text-sm text-slate-400">
            The rest of RupeePulse is still available. Reload the page or open another section from the navigation.
          </p>
          <button
            type="button"
            onClick={() => window.location.reload()}
            className="mt-5 rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold hover:bg-blue-500"
          >
            Reload page
          </button>
        </section>
      </main>
    )
  }
}

export default ErrorBoundary
