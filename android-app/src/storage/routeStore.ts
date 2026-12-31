import AsyncStorage from '@react-native-async-storage/async-storage';
import { PRIMARY_ROUTE_ID, RouteMemory } from '../vxn/contracts';

const INDEX_KEY = 'visionx:routes:index';
const routeKey = (id: string) => `visionx:route:${id}`;

export async function listRoutes(): Promise<string[]> {
  const raw = await AsyncStorage.getItem(INDEX_KEY);
  return raw ? (JSON.parse(raw) as string[]) : [];
}

export async function saveRoute(memory: RouteMemory): Promise<void> {
  await AsyncStorage.setItem(routeKey(memory.routeId), JSON.stringify(memory));
  const ids = await listRoutes();
  if (!ids.includes(memory.routeId)) {
    ids.push(memory.routeId);
    await AsyncStorage.setItem(INDEX_KEY, JSON.stringify(ids));
  }
}

export async function loadRoute(routeId: string): Promise<RouteMemory | null> {
  const raw = await AsyncStorage.getItem(routeKey(routeId));
  return raw ? (JSON.parse(raw) as RouteMemory) : null;
}

export async function deleteRoute(routeId: string): Promise<void> {
  await AsyncStorage.removeItem(routeKey(routeId));
  const ids = (await listRoutes()).filter((id) => id !== routeId);
  await AsyncStorage.setItem(INDEX_KEY, JSON.stringify(ids));
}

// Single-route helpers (V1 stores ONE primary route until the user deletes it)
export async function loadPrimaryRoute(): Promise<RouteMemory | null> {
  const primary = await loadRoute(PRIMARY_ROUTE_ID);
  if (primary) return primary;
  // Backward compatibility with an older route saved as route_01
  return loadRoute('route_01');
}

export async function savePrimaryRoute(memory: RouteMemory): Promise<void> {
  const normalized: RouteMemory = { ...memory, routeId: PRIMARY_ROUTE_ID };
  await saveRoute(normalized);
}

export async function deletePrimaryRoute(): Promise<void> {
  await deleteRoute(PRIMARY_ROUTE_ID);
  await deleteRoute('route_01');
}
