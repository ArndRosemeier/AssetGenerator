/**
 * The surface's data textures besides the look table (looks.ts): the albedo array (every picture a look reads), the
 * pose atlas (every skeleton's poses) and the palette (each instance's own colours). Each is one texture the one
 * surface shader binds, whatever reads it; what a thing needs is rows in them, never a texture of its own.
 *
 * The albedo array and the pose atlas grow by layers as they fill (a new texture, the same shader: the material's
 * texture nodes follow, `follow`).
 */
import { DataArrayTexture, DataTexture, FloatType, LinearFilter, NearestFilter, RepeatWrapping, RGBAFormat, SRGBColorSpace, UnsignedByteType, type Matrix4, type Texture } from 'three/webgpu';

/** A texture node that reads one of these textures (TSL `texture(...)`): its value is swapped when the texture grows. */
export interface Follower { value: Texture }

/** Texture nodes reading a growing texture, and the swap when it grows. */
class Followers {
  private readonly nodes: Follower[] = [];
  add(node: Follower): void { this.nodes.push(node); }
  swap(t: Texture): void { for (const n of this.nodes) n.value = t; }
}

function nearest(t: Texture): void {
  t.magFilter = NearestFilter; t.minFilter = NearestFilter; t.generateMipmaps = false; t.flipY = false;
}

/**
 * Every picture the looks read, as layers of one 2D array texture (sRGB bytes, `size` × `size`, repeating), by
 * number (`Look.albedo`). A layer is painted (`add`), or kept (`reserve`) and drawn from an image once it has
 * loaded (`draw`; in a browser).
 */
export class AlbedoArray {
  texture: DataArrayTexture;
  private data: Uint8Array;
  private used = 0;
  private readonly byName = new Map<string, number>();
  private readonly followers = new Followers();

  constructor(readonly size = 256, layers = 4) {
    this.data = new Uint8Array(size * size * 4 * layers);
    this.texture = this.make(layers);
  }

  /** A layer of sRGB bytes (`size` × `size` × RGBA), by name (once): its number. */
  add(name: string, pixels: Uint8Array): number {
    const bytes = this.size * this.size * 4;
    if (pixels.length !== bytes) throw new Error(`albedo layer "${name}": ${pixels.length} bytes, a layer is ${bytes}`);
    if (this.byName.has(name)) throw new Error(`albedo layer "${name}" added twice`);
    if (this.used === this.texture.image.depth) this.grow();
    const layer = this.used++;
    this.data.set(pixels, layer * bytes);
    this.byName.set(name, layer);
    this.texture.addLayerUpdate(layer);
    this.texture.needsUpdate = true;
    return layer;
  }

  /** A layer kept for a picture still to come (`draw`): clear (alpha 0) until then. */
  reserve(name: string): number {
    return this.add(name, new Uint8Array(this.size * this.size * 4));
  }

  /**
   * Draws a loaded image into `layer`, scaled to the layer's size (in a browser). `alpha`: only its alpha is kept
   * (white colour), for cards whose colour comes from elsewhere (hair, tinted per instance).
   */
  draw(layer: number, image: CanvasImageSource & { width: number; height: number }, alpha = false): void {
    if (!image.width || !image.height) throw new Error(`albedo layer ${layer}: the image is not loaded`);
    const canvas = new OffscreenCanvas(this.size, this.size), ctx = canvas.getContext('2d');
    if (!ctx) throw new Error('albedo: no 2D canvas to draw an image into a layer');
    ctx.drawImage(image, 0, 0, this.size, this.size);
    const pixels = new Uint8Array(ctx.getImageData(0, 0, this.size, this.size).data.buffer);
    if (alpha) for (let i = 0; i < pixels.length; i += 4) pixels[i] = pixels[i + 1] = pixels[i + 2] = 255;
    this.data.set(pixels, layer * pixels.length);
    this.texture.addLayerUpdate(layer);
    this.texture.needsUpdate = true;
  }

  /** A layer's number by its name. */
  id(name: string): number {
    const id = this.byName.get(name);
    if (id === undefined) throw new Error(`no albedo layer "${name}"`);
    return id;
  }

  follow(node: Follower): void { this.followers.add(node); }

  private make(layers: number): DataArrayTexture {
    const t = new DataArrayTexture(this.data, this.size, this.size, layers);
    t.type = UnsignedByteType;
    t.colorSpace = SRGBColorSpace;
    t.wrapS = RepeatWrapping; t.wrapT = RepeatWrapping;
    t.magFilter = LinearFilter; t.minFilter = LinearFilter;
    t.generateMipmaps = false;
    t.needsUpdate = true;
    return t;
  }

  private grow(): void {
    const old = this.data;
    this.data = new Uint8Array(old.length * 2);
    this.data.set(old);
    const before = this.texture;
    this.texture = this.make(before.image.depth * 2);
    this.followers.swap(this.texture);
    before.dispose();
  }
}

/** Frames (rows) in a layer of the pose atlas. */
export const ATLAS_ROWS = 256;
/** Floats a bone takes in a frame: the top three rows of its skinning matrix. */
const BONE_FLOATS = 12;

/**
 * Every skeleton's poses: a frame is a row of the atlas holding each bone's skinning matrix (bone × inverse bind, in
 * the thing's own frame) as three texels, the rows of a 3×4 matrix. Baked clips take a frame each; a pose set live
 * takes a frame it rewrites. An instance names two frames and the share between them, and a second pair fading out
 * (mesh.ts `iPoseA`, `iPoseB`). Frame 0 is the identity (a thing at rest).
 */
export class PoseAtlas {
  texture: DataArrayTexture;
  private data: Float32Array;
  private used = 1;
  private readonly dirty = new Set<number>();
  private readonly followers = new Followers();

  constructor(readonly maxBones = 96, layers = 1) {
    this.data = new Float32Array(maxBones * BONE_FLOATS * ATLAS_ROWS * layers);
    for (let b = 0; b < maxBones; b++) this.data.set(IDENTITY_ROWS, b * BONE_FLOATS);
    this.texture = this.make(layers);
  }

  /** `frames` frames in a row: the first one's number. */
  alloc(frames: number): number {
    const first = this.used;
    this.used += frames;
    while (this.used > this.texture.image.depth * ATLAS_ROWS) this.grow();
    return first;
  }

  /** Bone `bone`'s skinning matrix in frame `frame`. */
  write(frame: number, bone: number, m: Matrix4): void {
    if (bone >= this.maxBones) throw new Error(`pose atlas: bone ${bone}, at most ${this.maxBones} a skeleton`);
    const e = m.elements, o = (frame * this.maxBones + bone) * BONE_FLOATS;
    for (let r = 0; r < 3; r++) {
      this.data[o + r * 4] = e[r]!; this.data[o + r * 4 + 1] = e[4 + r]!; this.data[o + r * 4 + 2] = e[8 + r]!; this.data[o + r * 4 + 3] = e[12 + r]!;
    }
    this.dirty.add(Math.floor(frame / ATLAS_ROWS));
  }

  /** A whole frame at once: `rows` holds 12 floats a bone (three rows of a 3×4 matrix), its bones in order. */
  writeFrame(frame: number, rows: Float32Array): void {
    if (rows.length > this.maxBones * BONE_FLOATS) throw new Error(`pose atlas: ${rows.length / BONE_FLOATS} bones, at most ${this.maxBones} a skeleton`);
    this.data.set(rows, frame * this.maxBones * BONE_FLOATS);
    this.dirty.add(Math.floor(frame / ATLAS_ROWS));
  }

  /** Sends the layers written since the last time (once a frame, after the writes). */
  send(): void {
    if (!this.dirty.size) return;
    for (const l of this.dirty) this.texture.addLayerUpdate(l);
    this.dirty.clear();
    this.texture.needsUpdate = true;
  }

  follow(node: Follower): void { this.followers.add(node); }

  private make(layers: number): DataArrayTexture {
    const t = new DataArrayTexture(this.data, this.maxBones * 3, ATLAS_ROWS, layers);
    t.format = RGBAFormat;
    t.type = FloatType;
    nearest(t);
    t.needsUpdate = true;
    return t;
  }

  private grow(): void {
    const old = this.data;
    this.data = new Float32Array(old.length * 2);
    this.data.set(old);
    const before = this.texture;
    this.texture = this.make(before.image.depth * 2);
    this.dirty.clear();
    this.followers.swap(this.texture);
    before.dispose();
  }
}

const IDENTITY_ROWS = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0];

/** Texels in a palette row: skin (and the pieces shown), hair, three garment tints. */
export const PALETTE_TEXELS = 5;
/** Most optional pieces a thing may show or hide (bits of a float, exact to 24). */
export const PIECE_BITS = 24;
const ALL_SHOWN = 2 ** PIECE_BITS - 1;

/** An instance's own colours (linear rgb) and the optional pieces it shows (bit k: piece k + 1). */
export interface Colours {
  readonly skin?: ArrayLike<number>;
  readonly hair?: ArrayLike<number>;
  readonly tints?: readonly ArrayLike<number>[];
  readonly shows?: number;
}

/**
 * Each instance's own colours: a row per instance that has them (a person's skin, hair and clothes), named by its
 * instance (`iColor.w`). A vertex takes its colour from the row by its slot (mesh.ts `slot`: 1 skin, 2 hair, 3–5 a
 * tint; 0 its own colour). Row 0 is white with every piece shown, for everything without a row.
 */
export class Palette {
  readonly texture: DataTexture;
  private readonly data: Float32Array;
  private used = 1;

  constructor(readonly capacity = 4096) {
    this.data = new Float32Array(PALETTE_TEXELS * capacity * 4).fill(1);
    this.data[3] = ALL_SHOWN;
    this.texture = new DataTexture(this.data, PALETTE_TEXELS, capacity, RGBAFormat, FloatType);
    nearest(this.texture);
    this.texture.needsUpdate = true;
  }

  /** `rows` rows in a row: the first one's number. */
  alloc(rows: number): number {
    if (this.used + rows > this.capacity) throw new Error(`the palette is full (${this.capacity} rows)`);
    const first = this.used;
    this.used += rows;
    for (let r = first; r < this.used; r++) this.data[r * PALETTE_TEXELS * 4 + 3] = ALL_SHOWN;
    return first;
  }

  /** Sets row `row`'s colours (those given) and the pieces it shows. */
  set(row: number, c: Colours): void {
    const o = row * PALETTE_TEXELS * 4, put = (texel: number, rgb: ArrayLike<number> | undefined): void => {
      if (rgb) for (let k = 0; k < 3; k++) this.data[o + texel * 4 + k] = rgb[k]!;
    };
    put(0, c.skin);
    put(1, c.hair);
    c.tints?.slice(0, PALETTE_TEXELS - 2).forEach((t, k) => put(2 + k, t));
    if (c.shows !== undefined) this.data[o + 3] = c.shows;
  }

  /** Sends the rows to the GPU (once a frame, after the writes). */
  send(): void { this.texture.needsUpdate = true; }
}
