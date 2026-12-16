// Shows the chosen picture next to its 32 x 32 version. The real check happens on the server.
const input = document.getElementById("picture");
const photo = document.getElementById("photo");
const frame = document.getElementById("drop");
const canvas = document.getElementById("small");
const brush = canvas.getContext("2d");

// Before a picture is chosen, the frame shows an empty 32 x 32 grid of squares.
const tones = ["#231942", "#2b204f", "#33275c", "#3d2f6d"];
for (let y = 0; y < 32; y++) {
  for (let x = 0; x < 32; x++) {
    const sun = (x - 23) ** 2 + (y - 9) ** 2 < 17;
    const hill = y > 22 + 3 * Math.sin(x / 4.5) || y > 27 - 2 * Math.cos(x / 3);
    brush.fillStyle = sun ? "#ffb627" : hill ? ["#b5179e", "#a3148e", "#c42bad"][(x * 7 + y * 5) % 3] : tones[(x * 3 + y * 5 + x * y) % 4];
    brush.fillRect(x, y, 1, 1);
  }
}

input.addEventListener("change", () => {
  const file = input.files[0];
  if (!file) return;
  document.getElementById("pick-text").textContent = file.name.length > 28 ? file.name.slice(0, 25) + "..." : file.name;
  photo.onload = () => {
    const side = Math.min(photo.naturalWidth, photo.naturalHeight);
    brush.imageSmoothingQuality = "high";
    brush.clearRect(0, 0, 32, 32);
    brush.drawImage(photo, (photo.naturalWidth - side) / 2, (photo.naturalHeight - side) / 2, side, side, 0, 0, 32, 32);
    photo.hidden = false;
    frame.classList.add("loaded");
    document.getElementById("caption").textContent = "Left: your picture. Right: what the detector will see.";
  };
  photo.onerror = () => { photo.hidden = true; frame.classList.remove("loaded"); };
  photo.src = URL.createObjectURL(file);
});

for (const name of ["dragover", "dragleave", "drop"]) {
  frame.addEventListener(name, (event) => {
    event.preventDefault();
    frame.classList.toggle("over", name === "dragover");
    if (name === "drop" && event.dataTransfer.files.length) {
      input.files = event.dataTransfer.files;
      input.dispatchEvent(new Event("change"));
    }
  });
}
