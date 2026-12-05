const modules = [
  "Employee directory",
  "Time and attendance",
  "Policy vault",
  "KRA and performance",
  "HR assistant",
];

export default function App() {
  return (
    <main className="shell">
      <header className="topbar">
        <a className="brand" href="/" aria-label="Agentic HRMS home">
          <span className="brand-mark">H</span>
          <span>People<span className="brand-accent">Desk</span></span>
        </a>
        <span className="environment">Development scaffold</span>
      </header>
      <section className="welcome">
        <p className="eyebrow">PEOPLE OPERATIONS</p>
        <h1>One place for your people.</h1>
        <p className="intro">
          The HRMS foundation is ready. Product workflows will be added against
          their approved module specifications.
        </p>
        <div className="module-grid">
          {modules.map((module, index) => (
            <article className="module-card" key={module}>
              <span className="module-index">0{index + 1}</span>
              <h2>{module}</h2>
              <span className="module-status">Specification scaffolded</span>
            </article>
          ))}
        </div>
      </section>
      <footer>Agentic HRMS · Secure by design, guided by specifications.</footer>
    </main>
  );
}
