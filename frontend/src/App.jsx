function App() {
  return (
    <div style={{ textAlign: "center" }}>
      <h1>Driver Behavior Monitoring 🚗</h1>

      <img
        src="http://127.0.0.1:8000/api/video/mjpeg"
        alt="Live Feed"
        width="700"
      />
    </div>
  );
}

export default App;