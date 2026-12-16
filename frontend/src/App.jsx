import MapView from './components/MapView.jsx';
import './App.css';

function App() {
  return (
    <div className="app">
      <header className="site-header">
        <div className="brand">
          <span className="brand-mark" aria-hidden="true"><span>✓</span></span>
          <div>
            <h1>SafeBishkek</h1>
            <p>Пешеходная навигация</p>
          </div>
        </div>
        <span className="header-location"><span aria-hidden="true" /> Бишкек</span>
      </header>

      <main>
        <MapView />
      </main>
    </div>
  );
}

export default App;
