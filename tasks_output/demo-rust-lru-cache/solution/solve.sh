#!/bin/bash
set -euo pipefail

echo 'Applying TaskForge reference solution patch...'
cd /workspace

patch -p1 << 'EOF'
--- a/src/lru.rs
+++ b/src/lru.rs
@@ -1,1 +1,32 @@
+use std::collections::HashMap;
+
+pub struct LRUCache<K, V> {
+    capacity: usize,
+    map: HashMap<K, V>,
+    order: Vec<K>,
+}
+
+impl<K: Clone + Eq + std::hash::Hash, V: Clone> LRUCache<K, V> {
+    pub fn new(capacity: usize) -> Self {
+        Self { capacity, map: HashMap::new(), order: Vec::new() }
+    }
+    pub fn get(&mut self, key: &K) -> Option<&V> {
+        if let Some(pos) = self.order.iter().position(|x| x == key) {
+            let k = self.order.remove(pos);
+            self.order.push(k);
+            self.map.get(key)
+        } else {
+            None
+        }
+    }
+    pub fn put(&mut self, key: K, val: V) {
+        if self.map.len() >= self.capacity && !self.map.contains_key(&key) {
+            if !self.order.is_empty() {
+                let oldest = self.order.remove(0);
+                self.map.remove(&oldest);
+            }
+        }
+        self.map.insert(key.clone(), val);
+        if let Some(pos) = self.order.iter().position(|x| x == &key) {
+            self.order.remove(pos);
+        }
+        self.order.push(key);
+    }
+}
EOF

echo 'Reference solution successfully applied.'
