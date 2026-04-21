<template>
  <article class="card-skeleton" aria-busy="true">
    <div class="skeleton-line title" />
    <div class="skeleton-line" />
    <div class="skeleton-line short" />
  </article>
</template>

<style scoped>
.card-skeleton {
  display: grid;
  gap: 0.65rem;
  padding: 0.95rem;
  border: 1px solid rgba(148, 163, 184, 0.18);
  border-radius: 8px;
  background: #ffffff;
}

.skeleton-line {
  height: 0.8rem;
  border-radius: 999px;
  background: linear-gradient(90deg, #e2e8f0 0%, #f8fafc 48%, #e2e8f0 100%);
  background-size: 220% 100%;
  animation: sweep 1.2s ease-in-out infinite;
}

.skeleton-line.title {
  width: 46%;
  height: 1rem;
}

.skeleton-line.short {
  width: 68%;
}

@keyframes sweep {
  0% {
    background-position: 100% 0;
  }

  100% {
    background-position: -100% 0;
  }
}
</style>
