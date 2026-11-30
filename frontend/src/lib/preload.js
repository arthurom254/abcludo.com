const keep = [];

/** Decode images ahead of time and keep them in memory, so the first use never loads or stutters. */
export const preload = (urls) =>
  Promise.all(urls.map((src) => {
    const img = new Image();
    img.src = src;
    keep.push(img);
    return img.decode().catch(() => {});
  }));
