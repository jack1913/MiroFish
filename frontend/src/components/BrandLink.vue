<template>
  <router-link class="brand" to="/">
    <svg viewBox="0 0 46 32" aria-hidden="true">
      <ellipse cx="31.5" cy="16" rx="12.5" ry="14.5" fill="#fff" stroke="#1B659C" stroke-width="2.5" />
      <path transform="translate(29.5 4.5) scale(-.62 .92)" fill="#16305A" stroke="#fff" stroke-width="5" paint-order="stroke" d="M1.5 13C6 6.6 11 4.4 16 3.7 19 1 24 .2 28.5 1.2L27 4.4c5 1.2 8.6 3.3 11.2 5.9C40.5 8.5 43.5 5 47 3.6 45.3 9 45.3 16.5 47 22 43.5 20.8 40.5 17.5 38.2 15.4 33 20 26 22.3 19 21.8 11 21.3 5 18 1.5 13Z" />
    </svg>
    MiroFish
  </router-link>
</template>

<style scoped>
.brand {
  display: flex;
  flex: none;
  align-items: center;
  gap: 10px;
  color: var(--ink);
  font-size: 23px;
  font-weight: 800;
  letter-spacing: -0.01em;
  text-decoration: none;
}

svg {
  width: 46px;
  height: 32px;
}

@media (max-width: 900px) {
  .brand {
    gap: 7px;
    font-size: 21px;
  }

  svg {
    width: 40px;
  }
}
</style>
