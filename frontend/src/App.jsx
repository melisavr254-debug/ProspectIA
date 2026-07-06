import AudioRecorder from "./components/AudioRecorder";
import "./App.css";

function App() {
  return (
    <main className="app-container">
      <header className="header">
        <h1>ProspectIA</h1>
        <p>Automatización de resúmenes y calificación de llamadas</p>
      </header>

      <AudioRecorder />
    </main>
  );
}

export default App;