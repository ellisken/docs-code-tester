# TypeScript fixture

Needs a project with `typescript` and `zod` installed.

## Should pass

```ts
import { z } from 'zod';
const User = z.object({ name: z.string() });
console.log(User.parse(await loadUser()).name);
```

## Should fail

```ts
import { z, NotARealThing } from 'zod';
```

```typescript
import { z } from 'zod';
z.noSuchMethod();
```

```ts
import { thing } from 'zod/no-such-entry';
```

```ts
const x = = 1;
```

```ts
import { z } from 'zod';
z.string().min(1, { notAnOption: true });
```

## Should be notes, not failures

```ts
import { helper } from './helper';
helper();
```

```ts
async onEnter(): Promise<void> {
  this.session.say('hello');
}
```

```ts
const options = {
  model: 'x',
  ...
};
```

```ts
const session = new Session({
  stt: ...,
  tts: ...,
});
```

```ts
const el = <div className="x">hi</div>;
```

## Should be env, not fail

```ts
import { x } from 'definitely-not-installed';
```
