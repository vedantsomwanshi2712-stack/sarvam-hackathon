# The shared character

One 3D figure for both the voice interview and the sign language questions.
It is original work, made by `tools/character/build_character.py`.

See it move:

```bash
python -m http.server 8000 --directory web
# then open http://localhost:8000/character/
```

## Files

| File | What it is |
|---|---|
| `character.glb` | The figure: body, bones, hands and face |
| `character.js` | Loads it and gives simple controls: pose, expression, talking, blinking |
| `index.html` | A test page with a few poses |

## Bones

- Units are metres. +Y is up, the figure faces +Z, and +X is **its** left.
- The rest pose is a T-pose with palms facing down. Every bone has zero rotation there, so its axes line up with the world.
- Names follow the VRM 1.0 humanoid list, for example `leftUpperArm`, `rightHand`, `leftIndexProximal`, `leftThumbMetacarpal`. It is a plain GLB, not a VRM file.
- Each finger has three joints. Spread is a Y rotation on the `Proximal` bone. Each finger also has a `Tip` marker, such as `leftIndexTip`, to help with reaching a point.
- `leftEye` and `rightEye` turn the pupils. The `eyeLook…` shapes also move them, so use one or the other.
- There are no legs, so `hips` is the root.
- There are no forearm twist bones. Put about half of a palm turn on `LowerArm` and half on `Hand`, so the wrist does not pinch.

## Face

All 52 ARKit blendshape names are there (`browInnerUp`, `eyeBlinkLeft`, `jawOpen`, …), from 0 to 1.

## Playing captured motion

```js
const c = await Character.load(scene);
c.auto = false;                       // stop blinking and idle movement
c.bones.leftHand.quaternion.copy(q);  // for each bone, every frame
c.shape('browInnerUp', 0.8);
```
