
import MapView from './components/MapView.jsx';
import './App.css';

function App() {
  return (
    <div className="app">
      <header className="header">
        <h1>SafeBishkek</h1>
        <p>Безопасные пешеходные маршруты Бишкека</p>
      </header>

      <main>
        <MapView />
      </main>
    </div>
  );
}

export default App;
